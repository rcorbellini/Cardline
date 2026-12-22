"""O alvo de cada chefão (08/12/2026, o pedido do dono): o que a régua (`scripts/bichinho_chefoes_habilidades.py`) tem de
medir para dizer que ele é quem a ficha diz (`docs/bichinho-chefoes-identidade.md`, "O alvo de cada um").

Cada alvo é (o que diz, o contexto, a medida, a operação, o limite[, os níveis]). O contexto é `evento`, `reuniao` ou `furia`;
a medida é uma das chaves da régua (o docstring dela as lista) ou `razao_n` (a razão em vezes a do chefão do meio do nível,
`RAZAO_NIVEL`); o limite é um número ou outra medida, (contexto, medida[, quanto a mais]): `("reuniao", "ga:lore", 5)` quer
dizer "a da Reunião mais 5". O alvo vale nos três níveis da régua (`NIVEIS`: o bichinho da árvore de verdade do 60, do 120 e do
400, desde 21/12/2026); o sexto campo, quando há, dá a exceção de um nível (`furia`, `aceito` ou `aberto`, com o porquê e a medida de
quando entrou) ou outro limite nele. A leitura é `alvos(chave, nível)`.
Quem define e muda os alvos é o agente `bichinho-chefoes`; o dono decide o jeito.

Como os alvos foram escritos (o jeito aprovado pelo dono em 08/12/2026, a tabela "O jeito de cada um" da ficha):

- o "contra quem" sai do poder (o golpe da lore, o momento, o ajuste), e não do número: `ga:<peça>` é o quanto o golpe perde a
  mais que o arcano com a peça ligada (positivo, contra o golpe); `perde:<peça>:<build>`, `quedas:<peça>` e
  `sem_tanque:<peça>` dizem contra quem mais;
- o número (a defesa e a guarda) acompanha o poder: nos anti-alguma-coisa, o poder discrimina pelo menos tanto quanto a guarda
  (`ga:lore >= ga:defesa`); nos de casca, a defesa é o jeito dele (a carapaça do Escorpião, a casca do Golem);
- o jeito vale na Reunião (desde 09/12/2026, com o momento de cada irmão: o dono quer o mesmo chefão em todo contexto) e fica
  mais forte na fúria (o limite é a medida da Reunião mais alguma coisa);
- a dificuldade: o dano do trio no evento fica entre 0,85 e 1,15 vez o de hoje; desde a garra no ritmo do centro (11/12/2026),
  o de hoje é o de 08/12 vezes o que a garra muda em cada um (`GARRA_K`). E o "como tava" da vida: a vida de cada chefão de
  evento (`petdefense.EVENT_HP_K`) devolve o tempo de queda das salas de verdade de antes da garra, com 5% de folga (`semana`);
- o ruído da régua com 8 sementes é de uns ±5 pontos no `ga`, ±5% no dano e ±0,05 na razão (na fúria, mais). Os limites
  têm essa folga; um alvo na beira se confere com `--sementes 16`. Na sala de seis (a Reunião e a fúria), as quedas fazem
  o ruído ser o dobro: a diferença fúria − Reunião do `ga` variava ±10 pontos com 8 sementes (10/12/2026). Por isso a
  conferência mede a sala com `ROOM_SEEDS` (16) vezes as sementes: ±3. Um alvo de fúria se escreve contra a medida da sala
  com essas sementes, nunca contra a de 8.

A medida de hoje de cada alvo, e o que se viu num protótipo de cada mudança, está na ficha.
"""

from __future__ import annotations

from dataclasses import dataclass

from cardline import pet  # noqa: F401  (o pet primeiro: a ordem dos imports do jogo)
from cardline import petpower, petskills

# o dano do trio numa rodada no evento, hoje (08/12/2026, a régua com 8 sementes, antes de qualquer mudança da unicidade): a
# régua da dificuldade de cada um
DANO_HOJE = {
    "reigosma": 6426, "dragao": 51795, "kraken": 4708, "ent": 9851, "avetrovao": 41773, "sombra": 7342,
    "saporei": 12247, "mamute": 8635, "escorpiao": 8553, "grifo": 45732, "devoradorrei": 32184, "golem": 6143,
}
# a garra no ritmo do centro (11/12/2026, a escolha do dono; docs/bichinho-garra-relogio.md): o poder sai no ritmo do centro, e
# na luta dos chefões ele soma ao golpe. É uma regra dos bichinhos, de propósito e igual para os doze, e não de um chefão: o trio
# tira de 2% a 11% a mais no evento (a mediana, 5,5%). A régua da dificuldade passa a ser a de 08/12 com a garra: o `DANO_HOJE`
# vezes o quanto a garra muda o trio em cada chefão (com e sem ela, as mesmas 256 sementes; o ruído, ±1%). A faixa segue pegando
# a mudança no chefão, e não a dos bichinhos. O Sapo-rei saía dela (1,105 vez o de 08/12 antes, 1,166 com a garra) com o fator
# da mediana: a garra não mexe no jeito dele, só o achou perto do teto. O trio quase não sente a garra (o arcano dele já solta
# um poder por golpe, e o golpe e o tanque treinam a velocidade perto da média): na conta côncava, de 1% a 2% de pontos. As salas
# de verdade sentem de 6% a 13%, e a vida de cada chefão de evento as compensa (`petdefense.EVENT_HP_K`, 11/12/2026). A faixa
# segue no trio e na vida de antes: ela pega a mudança no jeito do chefão, e o "como tava" da vida é a `semana`
GARRA_K = {
    "reigosma": 1.107, "dragao": 1.024, "kraken": 1.066, "ent": 1.056, "avetrovao": 1.028, "sombra": 1.055,
    "saporei": 1.055, "mamute": 1.058, "escorpiao": 1.055, "grifo": 1.023, "devoradorrei": 1.026, "golem": 1.091,
}


# o pacote 1 do motor único (15/12/2026, o dono: "Ok", 14/12/2026): o bichinho contra o chefão segue a regra da arena (o
# crítico pelas faixas, a guarda sem teto, o segundo elemento na roda, o acerto, a sorte no dano e o poder no lugar do golpe). É
# uma regra dos bichinhos, igual para os doze, como a garra: o trio do evento muda de 0,88 a 1,08 vez (a mediana, 0,97; o poder
# no lugar do golpe tira mais do golpe, e os glass cannons, que se vencem pelo golpe, são os que mais sentem). O trio depois ÷
# antes, as mesmas 256 sementes, com o corpo de antes de cada chefão (o ajuste da carapaça do Escorpião fica fora do fator). A
# faixa segue pegando a mudança no chefão; a vida de cada contexto devolve o tempo de queda
MOTOR_K = {
    "reigosma": 1.076, "saporei": .966, "mamute": .973, "escorpiao": .942, "grifo": .891, "devoradorrei": .880,
    "dragao": .902, "kraken": 1.005, "ent": .967, "avetrovao": .905, "sombra": .984, "golem": .973,
}

# a v2 dos talentos no jogo publicado (21/12/2026, o dono: "liga junto"). Outra regra dos bichinhos, igual para os doze, como a
# garra e o pacote 1: o trio do evento muda de 1,02 a 1,21 vez (o trio com a v2 ÷ sem ela, `petskills.disable`, as mesmas 256
# sementes; `scripts/bichinho_v2_arcano_chefoes.py k`). Quem sobe é o arcano (o Canalizar com o Brilho dentro, a fusão, e a garra
# da v2), e o golpe desce um pouco (a faixa do crítico): sobem mais os chefões que o poder vence (o Golem, a Gosmatriz, o Kraken)
# e quase nada os frágeis (o Grifo, o Devorador, o Dragão). As habilidades não entram aqui: os bichinhos da régua (`BUILD_KITS`,
# seis graus) não chegam aos `petskills.NEED` pontos no galho.
# A primeira medida (1,13 a 1,49, o commit 2b63684) tinha dois erros da régua, corrigidos no `arena_balance.make` em 21/12/2026
# (`docs/bichinho-talentos-v2-arcano-chefoes.md`): ligar a v2 punha a ocasião na rede e trocava os itens de todo bichinho da
# régua (o arcano ganhava +24% e o golpe perdia 6% só disso), e o Brilho do kit valia inteiro por cima do Canalizar que já o tem.
# A faixa segue pegando a mudança no chefão, e não a dos bichinhos; a vida que devolve o tempo de queda é do dono
V2_K = {
    "reigosma": 1.208, "saporei": 1.133, "mamute": 1.144, "escorpiao": 1.110, "grifo": 1.015, "devoradorrei": 1.025,
    "dragao": 1.028, "kraken": 1.169, "ent": 1.131, "avetrovao": 1.085, "sombra": 1.132, "golem": 1.212,
}


def _faixa(key: str) -> list[tuple]:
    """A dificuldade de hoje, com 15% para cada lado: o dano do trio é o tempo da queda dele. Com a garra no ritmo do centro, a
    de 08/12 vezes o que ela muda (`GARRA_K`). E a vida do chefão de evento (`petdefense.EVENT_HP_K`): as salas de verdade dos
    eventos de 07 a 11/12/2026, com os bichinhos de hoje, caem no tempo de antes da garra, com 5% de folga (`semana`, 11/12/2026:
    o dono, "ok na subida da vida se for pra compensar a dificuldade e manter como tava")."""
    hoje = DANO_HOJE[key] * (GARRA_K[key] if petpower.GARRA_CENTRO else 1.0) * MOTOR_K[key] * (V2_K[key] if petskills.ON else 1.0)
    return [("a dificuldade: o trio não tira muito menos que hoje", "evento", "dano", ">=", round(hoje * .85)),
            ("a dificuldade: o trio não tira muito mais que hoje", "evento", "dano", "<=", round(hoje * 1.15)),
            ("como tava: a vida devolve o tempo de queda das salas de verdade de antes da garra e do pacote 1", "semana", "desvio", "<=", 5)]


# a noite de 08/12 inteira refeita (`noite`, em % das 176 rodadas de verdade): no motor de antes dos ajustes da Reunião (09/12/2026),
# 174 rodadas (98,9%). A trava do dono ("a tensão de não passar foi real, e deve se manter"), com 5% para cada lado. Vale para os
# três irmãos daquela noite: mudar qualquer um deles refaz a noite
NOITE_HOJE = 98.9


def _noite() -> list[tuple]:
    return [("a terça de 08/12 refeita não fica mais curta (a tensão do dono)", "terca", "noite", ">=", round(NOITE_HOJE * .95, 1)),
            ("a terça de 08/12 refeita não fica mais longa", "terca", "noite", "<=", round(NOITE_HOJE * 1.05, 1))]


# a cabeça nova da Rainha (12/12/2026, a etapa 2 aprovada pelo dono em 11/12): ela só cansa com a resposta do momento do filho
# dela. Com a resposta na sala da régua, abre em meio minuto (a medida de 12/12: de 0,2 s no Sapo-rei, que engole quem provoca
# no primeiro ataque, a 18 s); sem ela, fica presa a rodada inteira em todas as sementes (o dono: "bater muito não abre a cabeça")
def _rainha() -> list[tuple]:
    return [("a cabeça nova da Rainha abre com a resposta do momento", "rainha", "abre", "<=", 30),
            ("sem a resposta, a cabeça fica presa a rodada inteira", "rainha", "presa_sem", ">=", 100)]


# --- a régua da árvore v2 (21/12/2026) -----------------------------------------------------------------------------------
# O dono (21/12/2026): "refazer a régua, mas precisa cobrir o nível 400 também, que é onde estamos medindo o nível na arena, e
# precisa pôr nos checks da pipeline". A régua mede o bichinho da árvore de talentos de verdade (`petskills.tree_kit`) nos
# níveis 60, 120 e 400, com os itens da faixa da régua da arena (`H.pets_for`, `H.LEVELS`), e o jeito de cada chefão vale nos
# três. O kit de seis talentos do nível 60 (`BUILD_KITS`, a regra de antes da árvore) não é nenhum bichinho da v2: os alvos
# dele seguem valendo sem nível (`alvos(key, None)`), para os testes de cada mecanismo e para comparar com o antes.
NIVEIS = (60, 120, 400)
# os contextos que não dependem do nível da régua: a terça, a manhã e a semana são de bichinhos de verdade (o banco), e a cabeça
# da Rainha se confere uma vez, no 400 (a árvore de verdade do 60 e do 120 não dá a resposta do arcano nem a do grupo: a ficha,
# "A régua da árvore v2")
SO_UMA_VEZ = ("terca", "manha", "semana", "rainha")
NIVEL_UNICO = 400

# a razão golpe ÷ arcano do chefão do meio de cada nível: a mediana dos doze no evento (32 sementes, 21/12/2026). Com a árvore de
# verdade, o golpe vale mais contra um alvo só a cada nível (no 400 ele vence os doze, com a Fúria e sem ela): os limites da razão
# de antes (escritos para o kit do nível 60, onde o chefão do meio dava 0,8) não dizem a mesma coisa no 400. A `razao_n` é a razão
# em vezes esta: a posição do chefão na escala do nível. Ela guarda o jeito onde a razão de sempre fura pela escala
RAZAO_NIVEL = {60: 1.215, 120: 1.43, 400: 5.365}

# a dificuldade de cada chefão com a árvore de verdade (21/12/2026): o dano do trio no evento em cada nível (64 sementes), com os
# chefões que passavam a faixa de 08/12 (`DANO_HOJE` com os fatores dos bichinhos: a garra, o pacote 1 e a v2). A faixa segue
# pegando a mudança no chefão, de 0,85 a 1,15 vez esta, em cada nível. Ela é do jogo publicado (a v2 ligada): com a v2
# desligada, só a régua de antes (sem nível) tem a faixa
DANO_NIVEL: dict[int, dict[str, int]] = {
    60: {"reigosma": 1743, "saporei": 6196, "mamute": 3499, "escorpiao": 4309, "grifo": 23864, "devoradorrei": 17246,
         "dragao": 27329, "kraken": 2058, "ent": 4429, "avetrovao": 19662, "sombra": 3857, "golem": 2553},
    120: {"reigosma": 5939, "saporei": 17615, "mamute": 9483, "escorpiao": 11251, "grifo": 41080, "devoradorrei": 29231,
          "dragao": 48447, "kraken": 4775, "ent": 11637, "avetrovao": 35631, "sombra": 9511, "golem": 8261},
    400: {"reigosma": 308768, "saporei": 506173, "mamute": 305728, "escorpiao": 336656, "grifo": 755861, "devoradorrei": 524063,
          "dragao": 834655, "kraken": 106764, "ent": 334616, "avetrovao": 625254, "sombra": 229037, "golem": 307065},
}


@dataclass(frozen=True)
class Excecao:
    """O alvo que não vale num nível, com o porquê. `tipo`: `furia` (a Fúria do golpe fura o jeito; o dono aceitou em 21/12/2026:
    "o golpe de alvo único tem permissão de ser mais forte contra os chefes, se for um tradeoff de sofrer mais no PvP e na
    defesa"), `aceito` (o alvo fura e o dono o aceitou como está, com o porquê dele: a razão do Kraken e da Sombra no 400, "o
    golpe é focado em chefe", e o "furioso" do Kraken no 60 e no 120, 21/12/2026) ou `aberto` (o jeito não aparece no bichinho de verdade naquele nível, e não é pela Fúria: um ponto para o dono,
    na ficha). `hoje` é a medida de quando a exceção entrou (16 sementes): ela vale até a folga (`folga`), para a mudança que
    piora o alvo ainda aparecer."""
    tipo: str
    porque: str
    hoje: float

    def folga(self, metric: str) -> float:
        """O quanto o valor pode ir além do `hoje` (o ruído da régua com 8 sementes, e um pouco mais)."""
        return max(.2 * abs(self.hoje), .15 if metric.startswith("razao") else 3.0)


def furia(porque: str, hoje: float) -> Excecao:
    return Excecao("furia", porque, hoje)


def aceito(porque: str, hoje: float) -> Excecao:
    """O alvo que fura e o dono aceitou como está (21/12/2026), com o porquê dele: passa como a da Fúria (≈)."""
    return Excecao("aceito", porque, hoje)


def aberto(porque: str, hoje: float) -> Excecao:
    return Excecao("aberto", porque, hoje)


def _faixa_nivel(key: str, level: int) -> list[tuple]:
    """A faixa da dificuldade no nível `level` da régua (`DANO_NIVEL`): só com a v2 ligada."""
    hoje = DANO_NIVEL.get(level, {}).get(key)
    if not hoje or not petskills.ON:
        return []
    return [("a dificuldade: o trio não tira muito menos que hoje", "evento", "dano", ">=", round(hoje * .85)),
            ("a dificuldade: o trio não tira muito mais que hoje", "evento", "dano", "<=", round(hoje * 1.15))]


def alvos(key: str, level: int | None = None) -> list[tuple]:
    """Os alvos de `key` no nível `level` da régua: (o que diz, o contexto, a medida, a operação, o limite, a exceção ou None).
    Um alvo de `ALVOS` vale em todo nível; o sexto campo, quando há, troca o limite num nível ou dá a exceção dele (`Excecao`).
    Os contextos de `SO_UMA_VEZ` entram só no `NIVEL_UNICO`. Sem `level`, a régua de antes da v2, com a faixa de 08/12."""
    out = []
    for t in ALVOS.get(key, ()):
        text, ctx, metric, op, limit = t[:5]
        if level is not None and ctx in SO_UMA_VEZ and level != NIVEL_UNICO:
            continue
        if level is None and metric == "razao_n":  # a escala do nível não existe na régua de antes
            continue
        extra = (t[5] if len(t) > 5 else {}).get(level) if level is not None else None
        exc = extra if isinstance(extra, Excecao) else None
        if extra is not None and exc is None:
            limit = extra
        out.append((text, ctx, metric, op, limit, exc))
    if level is None:
        out += [x + (None,) for x in _faixa(key)]
    else:
        out += [x + (None,) for x in _faixa_nivel(key, level)]
        if level == NIVEL_UNICO:
            out += [x + (None,) for x in _faixa(key) if x[1] == "semana"]
    return out


ALVOS: dict[str, list[tuple]] = {
    # Curandeiro. Contra o golpe, a favor do poder: a tinta (o golpe erra, o poder não) e os braços que prendem dentro dela.
    # A guarda vale na janela da tinta, e a dureza volta pelo polvo que se refaz
    "kraken": [
        ("o arcano vale mais que o golpe (o anti-golpe)", "evento", "razao", "<=", .80,
         {400: aceito("o dono, 21/12/2026: o golpe é focado em chefe. A Fúria sai a cada recarga contra o chefão "
                      "sozinho e põe o golpe na frente; sem ela, 0,93 (sem a v2, 0,90): "
                     "o arcano e o golpe empatam. Desde que o erro na tinta quebra a sequência (21/12/2026), 1,66 → 1,21: a "
                     "Fúria ainda abre entre uma tinta e outra", 1.21)}),
        # (21/12/2026) a posição na escala do nível: no 400 o golpe vence os doze, e o Kraken é o que mais o segura
        ("o anti-golpe na escala do nível: o mais longe do golpe dos doze", "evento", "razao_n", "<=", .65),
        ("a tinta tira do golpe 20 pontos a mais que do arcano", "evento", "ga:lore", ">=", 20),
        ("a tinta, e não a guarda fixa, faz dele anti-golpe", "evento", "ga:lore", ">=", ("evento", "ga:defesa")),
        ("a tinta grossa e os braços também pegam o golpe (o empurrão pegava todos)", "evento", "ga:ajuste", ">=", 10),
        ("a tinta vai à Reunião: lá também é contra o golpe", "reuniao", "ga:lore", ">=", 10),
        ("na Reunião, o arcano segue à frente", "reuniao", "razao", "<=", .90,
         {60: aberto("o Leque do arcano abre com os três irmãos ao alcance e põe 60% do poder em cada um: o Kraken leva menos "
                     "(sem o Leque, 0,88); a tinta segue contra o golpe na Reunião (`ga:lore` +18)", 1.43),
          120: aberto("o Leque e a Fúria (sem a Fúria, 0,90; sem o Leque, 0,82); a tinta segue contra o golpe (+22)", 1.15),
          400: aberto("a Fúria e o Leque (sem as habilidades, 1,08; sem a v2, 0,72); a tinta segue contra o golpe (+20)", 2.19)}),
        # (21/12/2026) todo erro quebra a sequência da Fúria, também o da tinta: a tinta da Reunião passou a pegar o golpe muito
        # mais (+15 → +24 no 60, +22 → +32 no 120, 32 sementes), e a fúria, que já cobria a luta de tinta, quase não mudou (33 e 37):
        # a fúria segue acima da Reunião, mas menos de 10 pontos. No 400, onde era a exceção da Fúria, passa (34,9 contra 33,0)
        ("furioso, a tinta pega o golpe ainda mais", "furia", "ga:lore", ">=", ("reuniao", "ga:lore", 10),
         {60: aceito("o dono, 21/12/2026, com o erro na tinta quebrando a Fúria: a tinta da Reunião subiu mais que a "
                     "da fúria, que já cobria a luta de tinta; 33,4 contra 34,1 (32 sementes; a fúria +9 sobre a Reunião)", 33.4),
          120: aceito("o dono, 21/12/2026, com o erro na tinta quebrando a Fúria: 38,5 contra 41,9 (32 sementes; a "
                      "fúria +6,6 sobre a Reunião, que subiu de +22 para +32)", 38.5)}),
        *_rainha(),
    ],
    # Curandeiro. Contra o alvo único, a favor da área: a ninhada (o golpe num só fica nas crias, o poder em área as limpa).
    # A guarda vale enquanto há cria
    "reigosma": [
        ("o poder em área vale mais que o golpe num só", "evento", "razao", "<=", .80,
         {400: aberto("a árvore do 400: sem a v2 a razão já era 1,88, e a Fúria a leva a 4,05 (sem ela, 2,27). A ninhada segue "
                      "contra o golpe (`ga:lore` +23)", 4.05)}),
        ("a área na escala do nível: abaixo do chefão do meio", "evento", "razao_n", "<=", .85),
        ("a ninhada tira do golpe 15 pontos a mais que do arcano", "evento", "ga:lore", ">=", 15),
        ("a ninhada, e não a guarda fixa, a protege", "evento", "ga:lore", ">=", ("evento", "ga:defesa")),
        ("o tanque, que bate num só, perde para a ninhada 10 pontos a mais que a área", "evento", "perde:lore:tanque", ">=",
         ("evento", "perde:lore:arcano", 10)),
        ("na Reunião, a área segue à frente", "reuniao", "razao", "<=", .95,
         {60: aberto("a árvore de verdade já não passava sem a v2 (1,67), e o Leque põe o poder nas crias e nos irmãos (sem "
                     "ele, 1,14)", 2.95),
          120: aberto("a árvore de verdade já não passava sem a v2 (2,42)", 2.18),
          400: aberto("a árvore de verdade já não passava sem a v2 (1,79); a Fúria a leva a 4,16 (sem ela, 2,60)", 4.16)}),
        # (10/12/2026, o dono escolheu medir o mecanismo, sem o ruído das quedas) a parte do golpe que a cria segura: furiosa, a
        # ninhada vem mais vezes e segura mais. Era a razão da fúria contra a da Reunião menos 0,08 (−0,100 de verdade com o ritmo dos
        # golpes na Reunião, na beira). Com o ritmo, as crias já seguram 71% do golpe na Reunião (eram 62%), e a fúria soma uns 3
        # pontos perto do teto: a conferência dá +3,3 (71,0% → 74,4%; com 512 sementes, +3,2, o ruído de ±1,4)
        ("furiosa, as crias seguram mais o golpe", "furia", "crias", ">=", ("reuniao", "crias"),
         {60: furia("na beira: a Fúria do golpe bate na mãe nos seis segundos dela (sem a Fúria, 79,7 contra 77,7)", 78.65)}),
        *_rainha(),
        *_noite(),
    ],
    # Golpe. Contra o golpe, a favor do poder e do combo: o escuro (some, e só o poder e o combo a acham) e come quem cai. A
    # guarda não pode pesar mais que o escuro
    "sombra": [
        ("o arcano vale mais que o golpe", "evento", "razao", "<=", .80,
         {400: aceito("o dono, 21/12/2026: o golpe é focado em chefe. A Fúria (1,63 → 3,01; desde que o golpe no "
                      "escuro quebra a sequência, 2,72), e também a "
                     "árvore da v2 no 400: sem as habilidades, o arcano sozinho nela cai de 83.554 (sem a v2) para 39.730, e "
                     "nenhuma peça sozinha o devolve; sem a v2, 0,76", 2.72)}),
        ("o anti-golpe na escala do nível: bem abaixo do chefão do meio", "evento", "razao_n", "<=", .65),
        ("o escuro tira do golpe 20 pontos a mais que do arcano", "evento", "ga:lore", ">=", 20),
        ("o escuro, e não a guarda fixa, faz dela anti-golpe", "evento", "ga:lore", ">=", ("evento", "ga:defesa")),
        ("no escuro o poder a acha: o arcano quase não perde", "evento", "perde:lore:arcano", "<=", 10),
        ("o escuro vai à Reunião", "reuniao", "ga:lore", ">=", 10),
        ("na Reunião, o arcano segue à frente", "reuniao", "razao", "<=", .80,
         {60: aberto("o Leque do arcano espalha o poder nos irmãos (sem ele, 0,70; sem a Fúria, 0,85); o escuro segue contra o "
                     "golpe na Reunião (`ga:lore` +24)", 1.03),
          120: furia("sem a Fúria, 0,74 (com ela, 1,06; desde que o golpe no escuro quebra a sequência, 21/12/2026, 0,87)", 0.87),
          400: aberto("sem a v2 já era 1,06 com a árvore do 400; a Fúria a leva a 3,04 (sem as habilidades, 1,28)", 3.04)}),
        # (10/12/2026, o dono escolheu medir o mecanismo, sem o ruído das quedas) o tempo no escuro: na fúria, a fúria de dois
        # irmãos a deixa no escuro o tempo todo em que não come. Era `ga:lore` da fúria contra o da Reunião mais 5, que as quedas e a
        # comida embaralhavam (uns +7 de verdade; com o ritmo dos golpes na Reunião, +3,8). A conferência dá +19,6 (45,6% → 65,3%)
        ("furiosa, some mais: fica no escuro pelo menos 15 pontos da luta a mais", "furia", "escuro", ">=", ("reuniao", "escuro", 15)),
        # comer a tira do escuro (09/12/2026, o dono: diferente do Devorador): a refeição é à vista e o poder a espanta. Medida na
        # fase 3 da manhã de 09/12 refeita (`manha`), onde a comida e o Curandeiro da semana a faziam não cair. O dono: a soma com
        # o afixo da semana não é problema (a roleta da semana); a comida segue segurando, e quem responde com o poder a corta
        ("come quem cai: na fase 3, a comida segue segurando", "manha", "comida", ">=", 40),
        ("o poder a espanta: pelo menos um quarto da refeição se perde no susto", "manha", "susto", ">=", 25),
        ("a fase 3 da manhã de 09/12 segue dura: fica no máximo 5% do dano nela", "manha", "sobra", "<=", 5),
        *_rainha(),
    ],
    # Golpe, o glass cannon (09/12/2026, o dono: continua o atacante, não vira Escudo). Contra quem se sustenta (a vida grande e
    # a cura), a favor de quem derruba depressa (o golpe): a boca morde o que mais ameaça, arranca um pedaço da vida de quem pega
    # (não da vida do meio da sala: a conta forte sente) e deixa a fome (quem foi mordido não se cura: a regeneração, o roubo de
    # vida e a cura do poder; ninguém mais tem). No evento, a boca aberta (A fome) come o poder e o combo. O número: nenhum.
    # O jeito de verdade só aparece na terça (`terca`): as builds da régua quase não se curam e têm a vida parecida. `fome` é
    # chave nova: a cura que a fome segurou, em % da cura que a sala faria (como medir: a ficha, "O alvo de cada um")
    "devoradorrei": [
        ("o glass cannon: o golpe vale bem mais que o arcano", "evento", "razao", ">=", 1.80),
        ("a boca aberta (A fome) come o poder e o combo: tira do arcano 10 pontos a mais que do golpe", "evento", "ga:momento",
         "<=", -10),
        ("relevante: derruba pelo menos o que a Gosmatriz derrubou na mesma terça (por hora)", "terca", "quedas", ">=", 30),
        ("a conta forte sente: cada golpe dele tira pelo menos 2% da vida do bichinho mais forte", "terca", "forte", ">=", 2),
        ("a fome corta a cura: segura pelo menos 40% da cura que a sala faria", "terca", "fome", ">=", 40),
        ("furioso, a boca derruba mais", "furia", "quedas:lore", ">=", ("reuniao", "quedas:lore", 30)),
        *_rainha(),
        # (09/12/2026, o dono: "a forma do Devorador segurar mais não é defendendo, é derrubando") a noite que ele alonga vem da
        # mordida (quem cai não bate), e não do sumir: sem a mordida, a noite encurta; o escuro inteiro segura pouco mais que ela.
        # Trocou "a sala não tira dele muito menos que hoje" (o dano nele cai também quando ele derruba)
        ("segura derrubando: a mordida alonga a noite", "terca", "noite:mordida", ">=", 3),
        # (09/12/2026, o dono: "pode segurar aguentando um pouco na cura do roubo de vida [...] isso ajuda ele a ser um atacante
        # único"): o roubo de vida da mordida segura um pouco, e derrubar segura mais que curar
        ("aguenta um pouco: o roubo de vida da mordida alonga a noite", "terca", "noite:roubo", ">=", 1),
        ("derrubar segura mais que curar", "terca", "noite:derruba", ">=", ("terca", "noite:roubo")),
        ("e não sumindo: o escuro inteiro segura pouco mais que a mordida", "terca", "noite:lore", "<=", ("terca", "noite:mordida", 2)),
        ("a sala não tira dele muito mais que hoje", "terca", "dano", "<=", 95504),
        *_noite(),
    ],
    # Golpe. Contra o arcano, a favor do golpe: o Escudo de vento (desvia o poder e o combo) e a arrancada, mais vezes
    "grifo": [
        ("o golpe vale bem mais que o arcano", "evento", "razao", ">=", 1.80),
        ("o vento tira do arcano 8 pontos a mais que do golpe", "evento", "ga:momento", "<=", -8,
         {60: furia("na beira: na Fúria o poder do golpe não sai, e o vento não tem o que bloquear nele (sem ela, −14,7)", -7.93)}),
        ("a arrancada, no que mais ameaça, pega mais o arcano", "evento", "ga:lore", "<=", -10,
         {400: aberto("no 400 quem mais ameaça é o golpe (tira 3,6 vezes o arcano dele, e 6,5 com a Fúria): a arrancada vai nele "
                      "(sem a Fúria, +9,1). O jeito (contra quem mais bate) segue; o sinal da medida inverte", 13.95)}),
        ("na Reunião, o golpe segue à frente", "reuniao", "razao", ">=", 1.30),
        ("as arrancadas mais vezes também derrubam na Reunião", "reuniao", "quedas:ajuste", ">=", 10,
         {60: furia("sem a Fúria, 10,5", 7.88), 120: furia("sem a Fúria, 9,4 (na beira)", 7.95),
          400: aberto("era a Fúria (sem ela, 10,3); com o ganho por fase da main (a base do 400, 414 → 313 em cada força), 6,1, e "
                      "sem a Fúria, 5,6", 6.12)}),
        ("furioso, arranca mais", "furia", "quedas:lore", ">=", ("reuniao", "quedas:lore", 100)),
        *_rainha(),
    ],
    # Golpe. Contra quem não é tanque (o frágil), a favor da vida: o raio em todos como golpe da lore (no lugar da arrancada
    # do Grifo) e a Tempestade
    "avetrovao": [
        ("o golpe vale bem mais que o arcano", "evento", "razao", ">=", 1.80),
        ("o raio poupa quem tem vida: o tanque perde 10 pontos menos que o arcano", "evento", "perde:lore:tanque", "<=",
         ("evento", "perde:lore:arcano", -10),
         {400: aberto("no 400 o arcano não perde para o raio (com ele ligado, tira 33% a mais) e o tanque perde 3%: a régua não "
                      "vê o frágil castigado. As quedas do raio seguem (`quedas:lore` +38)", 3.11)}),
        ("o raio derruba os frágeis", "evento", "quedas:lore", ">=", 30),
        ("o tanque não puxa o raio (é em todos): sem ele, cai quase o mesmo", "evento", "sem_tanque:lore", "<=",
         ("evento", "quedas:lore", 40)),
        ("na Reunião, o raio também derruba", "reuniao", "quedas:lore", ">=", 20),
        ("na Reunião, o tanque perde menos que o arcano para o raio", "reuniao", "perde:lore:tanque", "<=",
         ("reuniao", "perde:lore:arcano", -5),
         {60: aberto("o tanque e o arcano perdem quase o mesmo (3,1 e 7,1; sem a Fúria, o mesmo)", 3.11),
          400: aberto("o tanque e o arcano perdem quase o mesmo (2,3 e 4,5)", 2.30)}),
        ("furiosa, o raio derruba mais", "furia", "quedas:lore", ">=", ("reuniao", "quedas:lore", 30)),
        *_rainha(),
    ],
    # Golpe. Contra quem luta sem tanque, com dano; a favor do tanque: o fogo no que mais bate, triplo em quem não provoca
    "dragao": [
        ("o golpe vale bem mais que o arcano", "evento", "razao", ">=", 1.80),
        ("o fogo triplo em quem não provoca: sem o tanque, cai bem mais", "evento", "sem_tanque:ajuste", ">=",
         ("evento", "quedas:ajuste", 40),
         {400: furia("sem a Fúria, 78,8 contra 76,0: na Fúria o golpe derruba o Dragão antes de o fogo pegar", 69.75)}),
        ("o sopro pede o tanque", "evento", "sem_tanque:lore", ">=", ("evento", "quedas:lore", 30)),
        ("quem provoca segura o fogo sem cair", "evento", "quedas_tanque", "<=", 10),
        ("na Reunião, o sopro também pede o tanque", "reuniao", "sem_tanque:lore", ">=", ("reuniao", "quedas:lore", 20)),
        ("furioso, o fogo derruba mais", "furia", "quedas:lore", ">=", ("reuniao", "quedas:lore", 20)),
        *_rainha(),
    ],
    # Curandeiro. Contra quem luta sem tanque, a favor do tanque: a língua como golpe da lore (engole o que mais bate; quem
    # provoca se oferece), no lugar da tinta do Kraken. O Dragão castiga com dano; ele, com tempo
    "saporei": [
        ("o equilibrado: o arcano não dispara na frente", "evento", "razao", ">=", .70),
        ("o equilibrado: o golpe não dispara na frente", "evento", "razao", "<=", 1.30,
         {120: furia("sem a Fúria, 0,91", 1.38),
          400: aberto("no 400 o golpe vence os doze (o chefão do meio, 5,37; sem a Fúria, 2,91): sem a Fúria, 2,85. Ele fica no "
                      "meio da escala (`razao_n` 0,98)", 5.14)}),
        ("o equilibrado na escala do nível: o arcano não dispara na frente do chefão do meio", "evento", "razao_n", ">=", .70),
        ("o equilibrado na escala do nível: o golpe não dispara na frente do chefão do meio", "evento", "razao_n", "<=", 1.30),
        ("com o tanque, a língua quase não tira do trio; sozinho, o golpe perde muito", "evento", "dano:lore", "<=",
         ("evento", "perde:lore:golpe", -25)),
        ("a língua não é a tinta do Kraken: não escolhe o golpe", "evento", "ga:lore", "<=", 10),
        ("na Reunião, quem provoca se oferece: o tanque perde, o golpe não", "reuniao", "perde:lore:tanque", ">=",
         ("reuniao", "perde:lore:golpe", 10)),
        ("furioso, engole mais", "furia", "perde:lore:tanque", ">=", ("reuniao", "perde:lore:tanque", 8)),
        *_rainha(),
    ],
    # Curandeiro. Contra o dano lento, a favor da Brasa (queimando não se cura) e da explosão: a cura, as raízes, a Raiz funda
    "ent": [
        ("o equilibrado: o arcano não dispara na frente", "evento", "razao", ">=", .70),
        ("o equilibrado: o golpe não dispara na frente", "evento", "razao", "<=", 1.30,
         {120: furia("sem a Fúria, 1,02", 1.52),
          400: aberto("no 400 o golpe vence os doze (o chefão do meio, 5,37): sem a Fúria, 2,88. Ele fica no meio da escala "
                      "(`razao_n` 0,98)", 5.26)}),
        ("o equilibrado na escala do nível: o arcano não dispara na frente do chefão do meio", "evento", "razao_n", ">=", .70),
        ("o equilibrado na escala do nível: o golpe não dispara na frente do chefão do meio", "evento", "razao_n", "<=", 1.30),
        ("só quem vence a Folha corta a raiz", "evento", "elemento", ">=", 30),
        ("a Raiz funda é a resposta do elemento", "evento", "elemento:momento", ">=", 25),
        ("a seiva não fecha a queimadura: a cura tira menos de quem vence a Folha", "evento", "elemento:papel", ">=", 10),
        ("a seiva também se refaz na Reunião", "reuniao", "perde:papel:golpe", ">=", 8,
         {120: aberto("na beira, e não é a Fúria (sem ela, 4,3)", 7.37)}),
        ("furioso, cura mais", "furia", "perde:papel:golpe", ">=", ("reuniao", "perde:papel:golpe", 8),
         {400: aberto("no 400 a fúria soma +1 (14,8 contra 13,7 na Reunião), e não é a Fúria (sem ela, 16,6 contra 13,1)", 14.78)}),
        *_rainha(),
    ],
    # Escudo. Contra o ritmo de todos, a favor do elemento que vence a Maré: a Nevasca (lenta em todos, menos em quem vence) e
    # as pontas de gelo (o da frente atordoado, o pé de todos em volta no gelo; separadas do pisão do Golem em 11/12/2026). A casca
    # de gelo no corpo
    "mamute": [
        ("só quem vence a Maré bate no ritmo", "evento", "elemento", ">=", 30),
        ("a Nevasca é a resposta do elemento", "evento", "elemento:momento", ">=", 25),
        ("a Nevasca pega o ritmo de todos: não vira anti-golpe", "evento", "ga:momento", "<=", 8),
        ("a Nevasca pega o ritmo de todos: não vira anti-arcano", "evento", "ga:momento", ">=", -8),
        ("a Nevasca tira o ritmo de verdade", "evento", "perde:momento:golpe", ">=", 15),
        ("na Reunião, as pontas de gelo tiram o ritmo de todos", "reuniao", "dano:lore", ">=", 8),
        ("furioso, o gelo pesa mais", "furia", "dano:lore", ">=", ("reuniao", "dano:lore", 8),
         {60: aberto("a fúria soma +3 (23,9 contra 20,9 na Reunião), e não é a Fúria (sem ela, o mesmo)", 23.91),
          120: aberto("a fúria soma +5,6 (24,5 contra 18,9), e não é a Fúria", 24.45)}),
        *_rainha(),
        *_noite(),
    ],
    # Escudo. Contra o golpe miúdo e quem cola, a favor do golpe forte: a carapaça (segura o golpe pequeno, o grande racha) e o
    # ferrão no que cola
    "escorpiao": [
        ("o tanque: golpe e arcano perto", "evento", "razao", ">=", .80),
        ("a carapaça segura o golpe miúdo do tanque mais que o forte do golpe", "evento", "perde:defesa:tanque", ">=",
         ("evento", "perde:defesa:golpe", 4)),
        ("a carapaça não é anti-golpe", "evento", "ga:defesa", "<=", 18),
        ("o ferrão no que cola: o golpe, que bate de perto, perde mais", "evento", "ga:lore", ">=", 5,
         {400: aberto("o golpe do 400 bate de longe (a Águia e o Atirador da árvore): o ferrão no que cola pega menos ele, e não "
                      "é a Fúria (sem ela, −7,1). Com o ganho por fase da main (a base do 400, 414 → 313 em cada força), −1,9 → "
                      "−13,2", -13.2)}),
        ("o ferrão não pede o tanque (não é o fogo do Dragão)", "evento", "sem_tanque:lore", "<=",
         ("evento", "quedas:lore", 10),
         {120: aberto("na beira com 8 sementes, com ele fora de cena no Enterrado (com 24, 49,5 contra 55,0; com 48, 47,2 contra 55,0)", 58.5),
          400: aberto("na beira com 8 sementes (com 16, 27,0 contra 30,2, e sem a Fúria, 24,8)", 27.0)}),
        ("na Reunião, a carapaça segue segurando o miúdo", "reuniao", "perde:defesa:tanque", ">=",
         ("reuniao", "perde:defesa:golpe", 4)),
        ("furioso, a carapaça fecha mais para o miúdo", "furia", "perde:defesa:tanque", ">=",
         ("furia", "perde:defesa:golpe", 6)),
        *_rainha(),
    ],
    # Escudo. Contra quem bate sozinho, a favor do grupo: a casca (o golpe e o poder não passam, o combo atravessa) e a Casca
    # de pedra (dois combos a quebram)
    "golem": [
        ("o combo faz boa parte do dano", "evento", "combo", ">=", 15,
         {60: aberto("o arcano da árvore do 60 solta o poder a cada 4 golpes (o kit de antes, a cada golpe): menos poderes "
                     "juntos; a Fúria tira mais (sem ela, 10,6)", 8.09),
          120: aberto("o arcano do 120 solta o poder a cada 3 golpes; sem a Fúria, 10,8", 5.38),
          400: aberto("na Fúria o poder do golpe não sai (sem ela, 13,6), e com o ganho por fase da main (a base do 400, 414 → "
                      "313 em cada força) nem sem a Fúria chega a 15 (era 15,6): 8,6 → 6,5", 6.46)}),
        ("a casca segura o golpe e o poder, e o combo atravessa", "evento", "combo:defesa", ">=", 8,
         {60: furia("sem a Fúria, 8,5", 7.17), 120: furia("sem a Fúria, 8,3", 3.75),
          400: aberto("o golpe do 400 atravessa a casca (sem a Fúria, 4,1)", 1.90)}),
        ("a Casca de pedra só cede ao combo", "evento", "combo:momento", ">=", 4,
         {60: furia("sem a Fúria, 4,2", 3.43), 120: aberto("sem a Fúria, 3,6", 1.18),
          400: furia("na beira desde o ganho por fase da main: 4,6 com 16 sementes (era 6,6), 2,1 com 8; sem a Fúria, 8,5", 2.10)}),
        ("o tanque: o golpe não some", "evento", "razao", ">=", .50),
        ("na Reunião, o combo atravessa a casca", "reuniao", "combo:defesa", ">=", 8,
         {60: furia("na beira: com 16 sementes, 8,2; sem a Fúria, 11,2", 7.64),
          400: aberto("o golpe do 400 atravessa a casca (sem a Fúria, 4,8)", -1.44)}),
        ("na Reunião, o grupo pesa", "reuniao", "combo", ">=", 12,
         {60: furia("sem a Fúria, 15,2", 10.93)}),
        ("furioso, só o grupo passa", "furia", "combo", ">=", ("reuniao", "combo", 3)),
        *_rainha(),
    ],
}
