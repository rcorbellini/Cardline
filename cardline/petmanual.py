"""O manual do jogador do bichinho (04/12/2026, o dono: "um manual pro jogador [...] nos '...' Mais pros jogadores consultar
e expor eles via rota pros agente").

É o único lugar oficial das regras para quem joga: a página mostra em Mais → Manual, e os programas leem em
`GET /api/pet/manual` (JSON, com o HTML de cada seção) ou `GET /api/pet/manual?formato=md` (o texto inteiro). O
`docs/bichinho-mecanicas.md` continua sendo o mapa de quem desenha o jogo; este é o de quem joga.

Os números saem das constantes do jogo (os f-strings abaixo), então um preço ou um limite que muda aparece sozinho. O
texto não: cada seção diz de que módulos ela fala (`sources`), e `scripts/manual_bichinho.py --conferir` lista os
commits nesses módulos desde a última revisão do manual. Mudou o jogo, revise a seção, suba `VERSION` e rode
`scripts/manual_bichinho.py` (a rotina de publicação, em `docs/operacao.md`, pede isso). O `docs/manual-bichinho.md`
é a cópia no git, para o diff mostrar o que mudou para quem joga."""
from __future__ import annotations

import html
import math
import re

from . import pet, petarena, petcall, pethora, petlive, petnoite, petreunion, petsessions, petchest, petdefense, petdex, petgear, petgoals, petlair, petlegacy, petleague, petpower
from . import petbehavior, petbond, petidentity, petlean, petmind, petmoments, petranch, petreunion, petshop, petskills, pettalents

VERSION = "2026.12.22.3"  # suba a cada revisão do texto (os programas usam para saber que precisam reler)
PATH = "/api/pet/manual"


# --- os números no jeito de escrever da página -------------------------------------------------------

def _n(x: float) -> str:
    """1.000, 2,5, 0,5: o número como a página escreve."""
    if float(x).is_integer():
        return f"{int(x):,}".replace(",", ".")
    return f"{x:,.2f}".rstrip("0").rstrip(".").replace(",", "X").replace(".", ",").replace("X", ".")


def _pct(x: float) -> str:
    return f"{_n(round(x * 100, 2))}%"


def _and(words: list[str]) -> str:
    words = list(words)
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " e " + words[-1]


def _h(seconds: float) -> str:
    """O tempo em horas, minutos ou segundos, na unidade em que ele é redondo."""
    if seconds >= 3600 and seconds % 1800 == 0:
        return f"{_n(seconds / 3600)} {'hora' if seconds == 3600 else 'horas'}"
    if seconds >= 60 and seconds % 60 == 0:
        return f"{_n(seconds / 60)} {'minuto' if seconds == 60 else 'minutos'}"
    return f"{_n(seconds)} segundos"


EL = {k: e["label"] for k, e in pet.ELEMENTS.items()}
ST = pet.STAT_LABELS
FOOD = {k: i["label"] for k, i in pet.ITEMS.items()}


def _beats(element: str) -> list[str]:
    i = pet.WHEEL.index(element)
    return [EL[pet.WHEEL[(i + 1) % 6]], EL[pet.WHEEL[(i + 2) % 6]]]


# --- as seções ------------------------------------------------------------------------------------
# Cada seção: a chave, o título, a linha que resume, o texto (o Markdown curto da página: parágrafos, listas com "- ",
# "### " para os subtítulos, **negrito** e `código`), o que um programa precisa saber a mais (`api`) e os módulos de que
# ela fala (`sources`, para o --conferir).

def _comeco() -> str:
    rare = {e: FOOD[k] for e, k in pet.RARE_OF.items()}
    return f"""\
O bichinho é o monstrinho da sua conta: ele come, brinca, dorme, treina, defende os lugares do mapa, luta e um dia vai
embora, deixando uma herança para o próximo. Quase tudo anda sozinho enquanto você está fora; a sua parte é cuidar,
escolher e deixar ele no lugar certo.

### O primeiro dia
- **Choque o ovo.** Sem nenhum monstrinho, o ovo do rancho é de graça: só dar um nome. Cada pipeline de abertura ou de
  cadastro também vira um monstrinho (veja *Ovos, reserva e despedida*).
- **Escolha o elemento antes que ele escolha.** Ele nasce sem elemento. A primeira afinidade que chegar a
  {_n(pet.AFF_MIN)} vira a **natureza** dele, para sempre. A comida de elemento dá {_n(pet.ITEM_AFF)} de afinidade, e a
  rara dá {_n(pet.ITEMS['fruta_estrela']['aff'])}. Até despertar, dê só a comida do elemento que você quer e a neutra
  ({FOOD['racao']} e {FOOD['biscoito']}).
- **Cuide das barras** (comida, alegria, energia e saúde) e **treine** as forças da sua build.
- **Deixe ele num lugar com defesa** quando sair: é ali que ele ganha experiência, moedas e itens sozinho. No começo,
  o lugar onde outros bichinhos fortes defendem rende muito mais do que defender sozinho.
- **Feche os objetivos do dia**: os três juntos dão {_n(petgoals.DAY_BONUS)} moedas a mais.

### As builds
Três builds formam o triângulo de duelos: o **golpe** vence o **arcano**, o **arcano** vence o **tanque** e
o **tanque** vence o **golpe**.
- **Tanque:** aguenta, provoca, segura e devolve o dano. Forças: {ST['vida']} e {ST['defesa']}.
- **Golpe:** o golpe comum, o crítico e a velocidade. Forças: {ST['forca']}, {ST['velocidade']} e {ST['destreza']}.
- **Arcano:** o poder do elemento. Força: {ST['inteligencia']}.

- **Suporte:** troca golpes, garra e vida por ajuda a outros bichinhos. Em duelo, continua pagando o custo das ações de apoio.

O ritmo e o alcance vão pelo **foco**: depois que a média das forças passa de {_n(petpower.FOCUS_MEAN)}, eles contam a parte da
{ST['velocidade']} e da {ST['destreza']} nas forças, não o tamanho delas. Crescer não acelera quem não treina velocidade, e o
golpe veloz bate bem mais que os outros. Acima de {_n(petpower.RATE_BANDS[0][0])} golpes por segundo, cada golpe a mais custa
mais, e o que as faixas tiram vira força no golpe; o teto, {_n(petpower.RATE_BANDS[-1][0])} por segundo, ninguém alcança.

O poder sai no **ritmo do centro**: a garra pede {petpower.GARRA} golpes ({petpower.GARRA_ARCANO} para quem segue o arcano, e os
talentos adiantam ou atrasam), e cada golpe enche o tanto do ritmo de quem tem a {ST['velocidade']} igual à média das
próprias forças. Quem treinou muita {ST['velocidade']} bate mais golpes comuns e solta o poder no mesmo ritmo dos outros;
quem treinou pouca enche mais a cada golpe. Quem já solta um poder por golpe transforma a sobra em força do poder. A Ficha
mostra de quantos em quantos segundos o poder sai. Na luta, a barra lilás abaixo da vida mostra a garra do bichinho. Ela
enche conforme ele ganha carga e baixa quando solta o poder ou participa de um combo.

A comida rara de cada elemento: {_and([f"{rare[e]} ({EL[e]})" for e in pet.WHEEL])}."""


def _barras() -> str:
    bands = "\n".join(f"- **{label}** (saúde a partir de {_n(at)}): {text + '.' if text else 'nada pesa.'}"
                      for at, _, _, label, text in pet.HEALTH_BANDS)
    pets = " ".join(f"*{c['label']}:* {c['text'][0].lower() + c['text'][1:]}" for c in pet.PETTING.values())
    scolds = " ".join(f"*{c['label']}:* {c['text'][0].lower() + c['text'][1:]}" for c in pet.SCOLDS.values())
    plays = _and([f"{p['label']} ({ST[p['stat']].lower()})" for p in pet.PLAYS.values()])
    return f"""\
São quatro barras, de 0 a 100: **comida**, **alegria**, **energia** e **saúde**. Elas caem com o tempo, e cada
cuidado mexe nelas.

### Os cuidados
- **Comer:** enche a comida. {FOOD['racao']} nunca acaba; as outras vêm das pipelines, dos lugares e da feira. A comida
  de elemento puxa a afinidade e também molda o jeito dele (veja **A comida molda**, em Quem ele é). O que ele adora
  mima mais ({_n(pet.SPOIL_ADORE)} de mimo; o que ele só gosta, 2).
- **Carinho:** alegria e vínculo. {pets}
- **Brincar:** alegria e prática na força da brincadeira (o mini jogo dela fica mais fácil): {plays}. Gasta energia.
- **Bronca:** respeito. A força certa depende de quão sensível ele é; forte demais machuca. {scolds}
- **Dormir:** recupera a energia. Dormindo, ele não treina nem é cuidado; acorde-o se precisar. Ele acorda sozinho quando a energia enche ou para de subir, sem esperar o fim do descanso.

O carinho e a brincadeira do mesmo tipo enjoam: o gosto volta em {_h(pet.REPEAT)}. O elogio logo depois de um treino
bom e a bronca logo depois de uma teima (até {_h(pet.JUDGE)} depois) são o que mais ensina.

### A saúde
{bands}

Ele adoece com fome e com tristeza (alegria abaixo de {_n(pet.SAD)}). **Doente e com fome, ele morre.** O remédio
comum devolve {_n(pet.REMEDY)} de saúde. O Boticário vende até {_n(pet.MED_DAY)} comuns por dia e tem uma cota
separada de {_n(pet.MED_DAY)} compras para o remédio forte e o tônico juntos. A segunda compra de cada cota custa o dobro.
No nível {_n(petshop.MED_EXTRA_LEVEL)} do Boticário, cada cota ganha uma terceira compra, pelo triplo da segunda
({_n(petshop.med_k(2))} vezes o preço do remédio).

### A energia e o energético
Treinar, brincar e o cuidado agitado gastam energia; dormir recupera. O {FOOD['guarana']} dá pique, mas **tira
saúde** ({_n(pet.BOOST_HEALTH['guarana'])} a {_n(2 * pet.BOOST_HEALTH['guarana'])} cada um) e rende menos um atrás do outro;
com a saúde abaixo de {_n(pet.BOOST_LIFE)}, cada energético tira um dia de vida. O boticário vende {_n(pet.BOOST_DAY)}
por dia, cada um pelo dobro do anterior ({_n(pet.ITEMS['guarana']['price'])}, {_n(2 * pet.ITEMS['guarana']['price'])} e
{_n(4 * pet.ITEMS['guarana']['price'])} moedas). O {FOOD['acai']} enche a energia toda e tira
{_n(pet.BOOST_HEALTH['acai'])} a {_n(2 * pet.BOOST_HEALTH['acai'])} de saúde.

### A personalidade
Quem decide o que ele faz é uma rede de neurônios que aprende com cada cuidado. Ela fica mais forte no jovem e no
adulto: ele passa a agir sozinho (comer, cochilar, passear, fazer carinho num amigo) e pode **teimar** no treino. O
humor do momento (a mente) muda o ritmo na luta: com a energia baixa, ele fica cansado e rende menos.

**Quem ele é** (Ficha → Quem ele é): seis eixos, cada um com dois lados, que nascem com ele. A **Coragem** (cauteloso ou
ousado), o **Laço** (independente ou protetor), a **Curiosidade** (apegado ao que conhece ou experimentador) e a
**Emoção** (estável ou intenso) são o valente, o carinhoso, o curioso e o sensível de antes, e pesam no que ele faz. A
**Disciplina** (impulsivo ou metódico) pesa em onde ele rende (a defesa); o **Orgulho** (humilde ou competitivo), no quanto
o resultado da luta ensina, em onde ele rende (a arena e a companhia) e, de dia, no quanto ele larga o posto. A criação
puxa a Disciplina (o disciplinado fica mais metódico, o selvagem mais impulsivo). O **Apetite** e o **Sono** são do corpo
(o guloso e o dorminhoco). Cada eixo tem o quanto ainda pode mudar, menos a cada fase.

**A comida molda:** a comida de cada elemento puxa um eixo. A pimenta (Brasa) puxa a Coragem, a fruta (Folha) o Laço, a
castanha (Rocha) a Disciplina, o mel (Raio) a Curiosidade, a alga (Maré) a Emoção e a amora (Sombra) o Orgulho; a rara do
elemento conta como duas. O que ele gosta puxa para o lado de cima (a pimenta que ele adora o deixa mais ousado); o que
ele detesta, comido assim mesmo, puxa para o de baixo (a pimenta que ele odeia o deixa escaldado, mais cauteloso). As
refeições do dia firmam quando ele dorme, e o diário conta ("Dormiu e acordou diferente..."). Uma noite move um eixo no
máximo {_n(petidentity.DIET_STEP * 100)} centésimos (três refeições do mesmo eixo enchem a noite), na medida do quanto ele
ainda muda, e a comida nunca move um eixo mais de {_n(petidentity.DIET_CAP * 100)} centésimos na vida: muda a dieta, o
eixo volta. Atenção antes de despertar: a comida que escolhe o elemento também molda o jeito.

**O nascimento** (no mesmo painel): o que vem travado no ovo. Cada ovo traz de dois a quatro **traços**, jeitos de ser
(o Teimoso, o Impulsivo, o Desconfiado, o Grudento...), e o raro traz mais traços, não mais força. Um traço nunca é bônus:
ele muda o que ele faz, e o mesmo traço ajuda num lugar e atrapalha noutro (o Teimoso segura o posto na defesa e não troca
de alvo na arena). O primeiro traço vem à vista; os outros aparecem quando ele vive um lugar em que pesam. As estrelas de
cada contexto (a arena, a defesa, os chefões, a expedição, a companhia e a coleção) são a leitura de onde o jeito dele
tende a render hoje: o talento de nascença, os eixos de agora, os traços, as Marcas que não sararam e o Juramento (cada
Marca e cada Juramento soma num lugar e tira de outro). Elas mudam com a vida dele; o "i" de cada lugar diz o porquê e
quantas estrelas ele tinha no ovo. A raridade só pesa na coleção. Ele também tem a **terra natal** e o tempo que adora e o que
detesta, e o tempo que ele adora dá o nome do jeito (o Calorento adora calor, o Friorento a neve, o Chuvoso a chuva, e
assim por diante): no tempo que ele adora, a alegria cai menos, ele descansa melhor e não sai à toa do lugar; no que ele detesta, é o
contrário, e ele pode voltar sozinho para o rancho (somado ao que o elemento já sente, nunca passa de um lado). Na arena e
no desafio, os traços já pesam nas decisões, nunca no dano (veja o jeito na luta, abaixo).

**Os Momentos** (no mesmo painel): de vez em quando, a vida dele abre um momento que pede a sua resposta: as **derrotas
seguidas** ({petmoments.STREAK} desafios perdidos em seguida para quem tem a força dele), a **primeira grande vitória**
(vencer alguém muito mais forte, uma vez na vida), **por um fio** (vencer com quase nada de vida), **vencer fácil demais**
({petmoments.EASY_RUN} vitórias seguidas contra quem é bem mais fraco), **o rival** (perder {petmoments.RIVAL_DEBT} vezes a
mais do que venceu para o mesmo), o **aliado salvo** e **caiu protegendo** (o socorro dele na Arena), **o chefão maior** (o primeiro grau
novo vencido de cada chefão do covil que ele chamou), **passou de quem veio antes** (o nível do último que foi para o
salão) e **o fim chegando** (aos {_n(round(petmoments.LIFE_END * 100))}% da vida). A resposta vale uma
vez e não tem volta (mesmo com duas respostas ao mesmo tempo, só a primeira conta): ela move os eixos de Quem ele é, na medida do quanto ele ainda muda nesta fase (o intenso sente
mais), e deixa uma **Marca**, que tem um lado bom e um custo, nunca um bônus. Se você não responder em
{petmoments.OPEN_DAYS} dias, ele decide sozinho, pelo jeito dele, e o diário diz que foi ele. Há no mínimo
{petmoments.GAP_DAYS} dias entre um momento e outro. Se ele for para o salão com um momento aberto, ninguém escolhe por
ele: fica na história que passou sem resposta.

**O que passa ao próximo:** nunca a personalidade inteira. O bichinho que nasce depois de outro traz a **Saudade** dele
(uma Paixão) e vai querer passar do nível a que ele chegou. Nada do jeito nem do que ele aprendeu na luta passa: cada
um tem o seu.

Algumas Marcas vêm de um padrão, sem pergunta: o **Calejado** ({petmoments.HARD_FIGHTS} desafios contra quem é mais
forte: cansa o mais forte de longe em vez de fugir), o **Traumatizado** ({petmoments.LOSS_RUN} derrotas seguidas: recua
cedo; sara com a Confiança alta) e o **Explorador** ({petmoments.EXPLORER} expedições longas). As feridas se curam e param
de pesar: o Desacreditado com uma vitória difícil, o Arrogante perdendo para alguém mais fraco. A Marca mais nova com
nome vira o **epíteto** dele ("o que não desiste", "o vingador").

**As Paixões:** o que ele sente por quem conhece, de 0 a 20: os laços dos combos, os rivais e os Momentos. A partir de
{petmoments.FAMOUS}, a Paixão fica famosa. Elas mudam com a vida: a amizade esfria quando eles passam mais de
{petmoments.WARM_GRACE} dias sem lutar juntos (até {_n(round(petmoments.FRIEND_FLOOR * 100))}% do que era) e esquenta quando voltam; a
rivalidade esfria sem se enfrentarem e, vencida {petmoments.RESPECT_AT} vezes a mais do que perdeu, vira **respeito**; o
amigo que o derruba muitas vezes vira rival (vale o saldo dos dois); a saudade e as Paixões dos Momentos diminuem devagar,
sem sumir. Na arena, ele corre para cobrir o amigo que está apanhando.

**As Paixões agem sozinhas:** do jovem em diante, quando ele encontra no mesmo lugar o amigo de Paixão forte (a partir de
{_n(round(pet.GIFT_AT))}), dá a ele, por conta própria, uma comida comum da sacola, a que o amigo mais gosta (a rara, a que dá
dia de vida e o remédio ficam para você decidir). Quando encontra o rival (a partir de {_n(round(pet.DUEL_AT))}), chama para o
1x1. São as mesmas ações que você faz, com as mesmas regras: o presente dele é o presente do dia da sua conta para aquele
bichinho, e o desafio dele conta nos desafios do dia. Cada uma, no máximo uma vez por dia. Quem decide é o jeito: o Laço
alto presenteia mais vezes, o Orgulho e a Coragem altos chamam mais vezes, e o cauteloso não chama o rival bem mais forte que
ele. O respeito (o rival que ele já venceu) não vira desafio.

**O Juramento:** uma vez na vida, do adulto em diante, e sem volta: Guardião, Duelista, Caçador, Andarilho, Companheiro
ou Livre. Não dá força: muda o que ele valoriza e, com isso, o jeito dele (o Guardião fica no posto e cobre o parceiro, o
Duelista encara o rival e aprende mais com cada luta, o Andarilho fica mais tempo fora e acha mais, o Livre decide
sozinho e obedece um pouco menos).

**A Assinatura** (no alto do painel): a ficha dele num desenho, a **Constelação**. O hexágono apagado é como ele
nasceu e o colorido é quem ele é agora; cada estrela é uma Marca, cada linha é uma Paixão (a amizade sai do Laço, a
rivalidade do Orgulho) e a cor vem do Juramento. Dois bichinhos nunca têm a mesma. Embaixo vêm o **Lema**, uma frase na
voz dele tirada do que manda nele agora (o Juramento, a Marca mais nova ou o eixo mais forte), e a **vida dele**, na
ordem em que aconteceu. Nada disso muda o que ele faz.

**O Vínculo** (no mesmo painel): como você cria ele, nos últimos {petbond.WINDOW} dias, em quatro barras. A **Confiança**
sobe com cada dia de cuidado ({_n(petbond.TRUST_DAY)} por dia, e mais {_n(petbond.TRUST_ON_TIME)} por cuidado na hora certa:
comer com fome, remédio doente, dormir cansado) e cai {_n(petbond.TRUST_MISS)} por dia sem ninguém e {_n(petbond.TRUST_SICK)}
por dia doente. O **Afeto** é o mimo (o carinho, o petisco, a brincadeira) e o **Respeito**, o treino e a bronca justa.
A **Autonomia** é o que ele faz sozinho entre tudo o que acontece com ele: é a barra de quem joga pouco. A **Lealdade** é a
leitura das quatro. A Confiança alta deixa ele mais obediente e a baixa, mais teimoso; a Autonomia alta põe um pouco de
teimosia (ele está acostumado a decidir). Os **Costumes** são o padrão que se repete, com nome: o Enjoado (quase sempre
a mesma comida) e o Paladar aberto, o carinho que ele ama, o Madrugador e o Notívago (a hora em que é cuidado), o
Esforçado (o mini jogo) e o Autodidata (o treino sozinho), e o Sente sua falta. Por enquanto, os Costumes só aparecem.

**O jeito na luta** (na arena e no desafio): a rede escolhe a jogada, e o jeito dele (os traços e as Marcas) muda o que
ela sente, em quem ele vai, a chance de ele seguir a escolha dela numa situação certa e as regras que ele dobra. O
Impulsivo larga a guarda na abertura, o Paciente espera a garra cheia para cercar, o Cauteloso recua ferido, o
Casca-grossa avança ferido, o Teimoso não troca de alvo, o Oportunista vai no mais ferido, o Grudento e o Protetor cobrem o
parceiro, o Esquentado corre atrás de quem o acertou e revida por mais tempo, o Sangue-frio não revida, o Leal sozinho
hesita, o Solitário não sente o parceiro e o Exibido cresce com plateia. Nenhum muda o dano: cada um rende num tipo de luta
e custa em outro. O Resiliente desaprende menos depois de perder, e o Aprendeu a mudar, mais.

**Como a luta ensina:** cada jogada que a rede escolheu vale pelo que ela causou até a próxima: o dano que ele deu, o que
levou, se ficou de pé (mais ainda quando já estava ferido) e se o parceiro estava junto. O que conta como bom depende dele
(os Instintos): o ousado liga mais para o dano que dá, o cauteloso para o que leva, o protetor para o parceiro junto, o
competitivo para o resultado, e o intenso sente tudo mais. O recuo que salvou fica mesmo numa luta perdida, e o avanço que
custou caro enfraquece mesmo numa vitória. A jogada ensina pelo quanto rendeu acima do que ele espera daquela situação
(os **Hábitos**: sozinho na briga, com o parceiro perto, muito ferido): cair estando ferido acontece com qualquer escolha
e não culpa o recuo. O resultado da luta inteira pesa pouco, pelo quanto surpreendeu (quem já esperava perder aprende
pouco com mais uma derrota), e o que ele aprende na luta volta devagar para o jeito de nascença.

**O dia e o sono:** as lições de luta do dia ficam num rascunho, e ele aprende quando dorme: acorda diferente, e o diário
conta em quê. Sem sono por {_n(petmind.DRAFT_MAX // 3600)} horas, o rascunho firma assim mesmo. A fase pesa: cada lição do
filhote vale {_n(petmind.PHASE_LEARN['filhote'])} vez a do adulto, e ele esquece mais depressa; a do veterano vale
{_n(petmind.PHASE_LEARN['veterano'])}, e ele guarda quase tudo.

**O ensino pela reprise:** na Cabeça, as jogadas das últimas lutas (das últimas {_n(petmind.TEACH_WINDOW // 3600)} horas)
podem ser elogiadas ou corrigidas: a proteção que salvou, o avanço que custou caro. Até {petmind.TEACH_DAY} por dia, uma
vez por jogada, e o mesmo ensino vale cada vez menos. Ensina, não programa: entra no rascunho e firma quando ele dorme.

**O jeito nos outros lugares:** onde a rede não escolhe jogadas, o jeito entra pela regra do lugar, também sem mexer no
dano. Na **defesa**, ele muda quantas vezes ele insiste no alvo antes de trocar (o Teimoso insiste, o Inquieto e o
Desconfiado trocam cedo) e o quanto ele larga o lugar à toa (o Leal e o Protetor ficam, o Inquieto e o Impulsivo saem).
Nos **chefões**, ele muda a distância de base que ele guarda do chefão (o Impulsivo, o Esquentado e o Casca-grossa colam e
apanham mais; o Cauteloso e o Desconfiado ficam longe e apanham menos) e a chance de sair do combo avisado, e a rede escolhe
por cima (abaixo); no Automático, o Oportunista larga o papel e vai no irmão mais ferido. Na **expedição**, ele muda o tempo fora (o Xereta e o Casca-grossa
demoram, o Grudento, o Leal e o Caseiro voltam cedo), o quanto ele acha (o Xereta e o Inquieto acham mais) e se ele encara o
guardião (o Desconfiado e o Cauteloso dão a volta e voltam sem as coisas do fim). No **rancho**, o Caseiro rende
{_n(round((petlean.RANCH["caseiro"] - 1) * 100))}% a mais no ofício e o Inquieto, {_n(round((1 - petlean.RANCH["inquieto"]) * 100))}% a menos;
em troca, o Caseiro larga mais o posto da defesa. No **mapa**, com o Xereta no time, a cena da Praça (beber no chafariz,
examinar a laranja) sai mais vezes: até metade das rodadas, em vez de uma em três. O **Catador**, raro, é o achador:
traz {_n(round((petlean.TRIP["catador"]["luck"] - 1) * 100))}% mais da expedição e, na defesa, a comida e o guaraná de cada nível novo caem
{_n(round((petlean.LOOT["catador"] - 1) * 100))}% mais vezes. Em troca, luta muito pior: em mais da metade das jogadas ele larga a briga
para catar o que caiu, não revida e sente mais a pancada; na defesa, sai do posto atrás do que brilha, e nos chefões
quase não sai do combo avisado.

**O dia e a noite:** a noite da cena (das {petlean.NIGHT[0]}h às {petlean.NIGHT[1]}h, no horário do jogo) muda o peso dos eixos. À
noite pesam a Coragem (o ousado avança mais, o cauteloso hesita e volta para casa), a Curiosidade (o experimentador
passeia e acha mais na expedição que sai à noite, o apegado fica no lugar), o Laço (o protetor gruda no parceiro, o
independente sai sozinho) e a Emoção (o intenso fica triste mais depressa, sente mais a pancada e aprende mais com a
derrota; o estável, o contrário). De dia pesam a Disciplina (o metódico treina melhor, o impulsivo pior) e o Orgulho (o
competitivo chama o rival mais vezes e sai mais do lugar, o humilde fica com o time). Cada eixo tem dois lados: todo
bichinho ganha numa hora e perde noutra, e nada muda o dano.

Onde a rede decide (o mapa completo em Treino → Cabeça → Na luta):
- **Na arena e no desafio**, ela escolhe o jeito a cada {_n(petarena.DECIDE)} s: avançar, guardar, cercar ou recuar. O
  temperamento muda o que ela sente, e o que ela aprendeu muda a escolha. O alvo é regra, e a regra troca a escolha em
  quatro casos: a rede quieta, o revide depois de apanhar, cercar sem garra e a guarda cansada.
- **Na defesa**, ela não escolhe jogadas: só o humor da hora mexe nas forças do posto.
- **Nos chefões**, ela escolhe o jeito com o chefão a cada {_n(petreunion.THINK_EVERY)} s: colar, guardar distância, guardar o
  poder ou sair do combo, com a dor, a vantagem e o parceiro perto. Ele lembra o que cada jeito rendeu na rodada inteira
  contra cada chefão e leva o melhor como plano (contra o Dragão, por exemplo, aprende a guardar distância); às vezes
  tenta outro (o experimentador mais, o apegado menos). Cada rodada também ensina a mesma rede da arena.
  No Automático, o traço mais forte escolhe o papel.
- **O elogio e a bronca** ensinam só o obedecer e o teimar do último treino (por {_n(pet.JUDGE / 60)} minutos). Na luta,
  ela aprende pelo resultado: quem vence o desafio reforça tudo o que fez e quem perde enfraquece; na arena, só o campeão
  da rodada reforça, e os outros enfraquecem.

Em **Na luta**, a página mostra a rede dele nas mesmas situações de luta, ao lado de um gêmeo neutro (a mesma rede, sem
temperamento nem elemento): o que é de nascença e o que ele aprendeu. Mostra também as decisões das lutas dos últimos
{_n(petbehavior.KEEP_DAYS)} dias e o que ensinou a rede."""


def _elemento() -> str:
    rows = "\n".join(f"- **{EL[e]}:** puxa {ST[pet.ELEMENTS[e]['pull']].lower()}, segura "
                     f"{ST[pet.ELEMENTS[e]['damp']].lower()}. {pet.ELEMENTS[e]['text']} Forte contra {_and(_beats(e))}."
                     for e in pet.WHEEL)
    return f"""\
São seis elementos numa roda: cada um é forte contra os dois seguintes. A **natureza** (o primeiro elemento, que
desperta com {_n(pet.AFF_MIN)} de afinidade) nunca muda; ela dá a cor, a espécie e o ofício no rancho. No treino, a
força que o elemento puxa rende {_pct(pet.PULL - 1)} a mais, e a que ele segura rende {_pct(1 - pet.DAMP)} a menos.

{rows}

### O segundo elemento
Com {_n(pet.AFF_SECOND_MIN)} de afinidade em outro elemento, ele ganha o **segundo elemento**, que soma no golpe e na
roda (a força que ele puxa rende {_pct(pet.PULL2 - 1)} a mais no treino). Outro elemento só toma o lugar quando passa o
atual em {_pct(pet.AFF_SWAP - 1)}. Uma comida rara de outro elemento pode bastar: escolha o segundo com cuidado.

### O Elixir do avesso
O boticário no nível {petshop.ELIXIR_LEVEL} vende o Elixir ({_n(petshop.ELIXIR_PRICE)} moedas, um por semana por conta):
um gole inverte o par, e o segundo elemento passa a liderar o golpe, a roda, o poder e o treino. Outro gole volta. A
cor, a espécie, as formas e o ofício ficam com a natureza.

### O clima
Cada lugar tem o seu tempo, que muda a cada {_h(pet.WEATHER_STEP)} e é o mesmo para todo mundo. Cada elemento gosta de
uns tempos e não de outros: gostando, a alegria cai mais devagar, ele descansa melhor e bate mais forte na defesa."""


def _treino() -> str:
    games = "\n".join(f"- **{ST[s]}: {g['label']}.** {g['how']}" for s, g in pet.GAMES.items())
    steps = list(pet.TRAIN_YIELD) + [(None, None)]
    stages = _and([f"{_pct(k)} " + (f"do nível {n} ao {nxt - 1}" if nxt else f"do nível {n} em diante")
                   for (n, k), (nxt, _) in zip(steps, steps[1:])])
    return f"""\
Seis forças: {_and([ST[s].lower() for s in pet.STATS])}. O treino pede pelo menos {_n(pet.TRAIN_ENERGY)} de energia e
gasta 18 de energia e 8 de comida. Ele treina **onde está**, sem sair do lugar, então a defesa dele continua.

A barra de cada força mostra de onde veio cada ponto, numa cor para cada origem: o que ele trouxe ao **nascer** (a
espécie, a raridade e a herança), o que os **níveis** deram, o que foi **investido** (o treino, o Campo, as pipelines,
os itens) e o que os **talentos** da árvore somam em combate.

### O mini jogo
Cada força tem o seu. Uma nota a partir de {_pct(pet.GAME_DONE)} completa o treino; abaixo de {_pct(pet.GAME_FAIL)} conta
como falha. Com **Sozinho** ligado, ele treina sem o mini jogo e a nota sai do foco dele. Você tem
{_h(pet.GAME_TIME)} para terminar.
{games}

### O que pesa no treino
- **A obediência:** ele pode **teimar** (gasta 6 de energia e não treina) ou treinar a força em que tem mais talento.
  Uma bronca logo depois da teima ensina; um elogio logo depois de um treino bom, também.
- **O talento** de cada força (a semente dele e a raridade) e **o elemento** (a força puxada rende mais).
- **O nível:** o treino rende {stages}.
- **O Campo de treino:** com amigos acordados lá, cada um soma {_pct(pet.TOGETHER_K)} (até {pet.TOGETHER_MAX}). Parado
  no Campo, ele repete sozinho o último treino a cada {_h(pet.DRILL_EVERY)}, até {pet.DRILLS} por visita.

### O treinador
Na ficha, o treinador mede uma rodada de 30 segundos de **ataque** (o dano por segundo, os críticos, o dano médio de cada
golpe e de cada poder e de quantos em quantos segundos o poder sai) ou de **defesa** (o que ele leva, esquiva e segura),
sem gastar nada. O treinador nunca cai: a rodada vai sempre até o fim, e o dano por segundo é o que se sustenta.
Use antes e depois de trocar um item ou um talento: o número de "poder do equipamento" sozinho não diz se a luta melhorou.

### O Elixir do molde
Errou a build? O boticário vende o Elixir do molde ({_n(petshop.POTIONS[petshop.MOLDE][2])} moedas, um por semana por conta).
Na ficha, em Treino, você diz a parte de cada força, e ele redistribui **o que foi investido** (o treino, o Campo, as
pipelines, os itens e a forma rara). O que veio ao nascer e o que os níveis deram ficam onde estão. A conta anda em
treinos: cada ponto sai pelo talento e pelo elemento da força de onde vem e entra pelos da força de destino, então mover
para a força de talento baixo dá menos pontos, como o treino daria. O elemento é o da natureza: o Elixir do avesso não muda
a conta."""


def _crescer() -> str:
    g = pettalents.GATES
    gates = (f"o 1º (+{g['1'][1]}) abre o grau III, o 2º (+{g['2'][1]}) abre os graus IV e V, o 3º (+{g['3'][1]}) vem depois do "
             f"grau V e o 4º (+{g['4'][1]}) completa o talento")
    paths = "; ".join(f"**{p['label']}** ({_and([o['label'] for o in p['options'].values()])})" for p in petpower.PATHS.values())
    rar = "; ".join(f"{r['label'].lower()} {r['stars']}★" + (f", +{r['days']} dias de vida" if r['days'] else "")
                    for r in pet.MON_RARITIES.values())
    bands = []
    for a, b, k in zip(pet.GAIN_LEVELS, pet.GAIN_LEVELS[1:] + (None,), pet.LEVEL_STAGE_GAIN.values()):
        if bands and bands[-1][2] == k:  # duas faixas com o mesmo ganho viram uma
            a = bands.pop()[0]
        bands.append((a, b, k))
    steps = _and([(f"do nível {_n(a)} ao {_n(b - 1)}" if b else f"do {_n(a)} em diante") + f", {_n(round(k * 100))}%"
                  for a, b, k in bands])
    return f"""\
A experiência vem do treino, das brincadeiras, das pipelines, das lutas e da defesa. Cada nível dá um pouco em todas
as forças, e a raridade do monstrinho multiplica isso e dá mais vida: {rar}. O ganho por nível cai com o nível: {steps}
do ganho cheio. Quem passou do nível 200 antes dessa regra foi convertido uma vez: as forças ficaram como se ela valesse
desde sempre, iguais às de quem chega depois no mesmo nível (o treino, os itens e a árvore não mudaram).

### As fases
{_and([f"{label} no nível {lvl}" for (_, label, _), lvl in zip(pet.STAGES, pet.STAGE_LEVELS)])}. Cada fase muda o
corpo: o jovem ganha a **forma** (a força mais treinada até ali), o adulto a marca do **jeito** como foi criado (o mimo e
o respeito) e o veterano a **segunda forma** (a segunda força mais treinada). Depois de sair, nenhuma muda. Algumas
combinações de elemento, forma e jeito despertam uma **forma rara**, que dá +{pet.RARE_GAIN} em todas as forças.

### O jeito
O **mimo** sobe com o carinho e o petisco; o **respeito**, com o treino, o elogio e a bronca na hora certa. Os dois
começam em {_n(pet.RAISE_START)} e vão de 0 a 100, e o **vínculo** é a média deles. No nível {pet.STAGE_LEVELS[2]} o jeito trava, nesta ordem:
- vínculo abaixo de {pet.STYLE_WILD}: **{pet.STYLES["selvagem"]}**;
- mimo mais de {pet.STYLE_GAP} pontos acima do respeito: **{pet.STYLES["mimado"]}**;
- respeito mais de {pet.STYLE_GAP} pontos acima do mimo: **{pet.STYLES["disciplinado"]}**;
- os dois mais perto que isso: **{pet.STYLES["equilibrado"]}**.

Até travar, a ficha mostra as duas barras e o jeito que sairia hoje, com o vizinho quando faltam até
{pet.STYLE_NEAR} pontos para virar. Pelo token, o mesmo vem em `pet.raising`.

### Os talentos
Um ponto a cada {pettalents.MILESTONES[0]} níveis, até {pettalents.CAP} pontos. A árvore tem quatro ramos (golpe, tanque,
arcano e suporte), e cada talento vai do grau I ao V. Entre os graus há os **nós de atributo**, que também gastam um ponto e
somam no atributo do ramo: {gates}.

- **A trava do grau III:** para aprender o grau III de um talento, escolha antes o primeiro nó de atributo dele. Para
  os graus IV e V, o segundo nó.
- **O grau V** de alguns talentos tem duas versões: escolha uma.
- **O valor de verdade:** o texto do talento diz o que ele promete. No detalhe dele na árvore, o bloco **Na Ficha** mostra o
  que muda nos números da luta (antes e depois), hoje e com o próximo grau, depois das faixas e da potência da arena. Acima de
  50% de crítico, por exemplo, um talento de crítico rende bem menos que o texto. O talento que não muda a Ficha age na luta
  (a área, os efeitos, quem vem nele, a ajuda aos aliados).
- **As escolhas únicas:** cada talento completo (os quatro nós) libera a próxima escolha única, na ordem: {paths}.
- **Refazer:** ele bebe o Elixir do esquecimento: os pontos da árvore voltam para gastar e as escolhas únicas abrem de
  novo. O boticário vende um por semana por conta ({_n(petshop.POTIONS[petshop.ESQUECER][2])} moedas).
{_arvore_nova()}
- **Suporte:** Golpe de Socorro cura o aliado com a menor porcentagem de vida. Bolha de Guarda divide a proteção
  entre os aliados ao alcance. Ombro Amigo assume parte da pancada e Partilha de Fôlego entrega garra. Limpar a Ferida
  remove veneno, queimadura ou sangramento. Abrir a Guarda prepara o golpe do companheiro. Passo de Resgate aproxima o suporte
  do ferido e Reserva de Vida separa parte da vida máxima do suporte para impedir uma queda.
- **Nós de suporte:** cada ponto de Alcance de ajuda aumenta o raio em 0,12 unidade. Cada ponto de Força da ajuda
  acrescenta 0,3% à cura, à bolha de absorção, à garra entregue e ao dano preparado para outro atacante.
- **Versões do grau V:** Manto Elemental substitui a absorção por dois segundos de imunidade ao elemento primário
  ativo do suporte. Cada aliado pode receber o manto do mesmo elemento a cada 12 segundos. Revezamento deixa a limpeza
  adiantar o ataque de quem foi socorrido, cedendo tempo do próprio suporte.
- **Seis escolhas únicas de suporte:** Dupla de Confiança fortalece a cura do primeiro parceiro, Cúpula de Emergência
  segura a bolha até a pancada, Tomar a Frente provoca ao terminar o resgate e Maré de Socorro divide a cura. No último
  marco, Último de Pé usa a vida do suporte para completar a reserva ou Chamado de Volta gasta um poder para cortar
  30% do tempo de retorno que resta ao aliado. O chamado só vale uma vez por queda e enquanto a luta permite voltar.
- **A lembrança:** o bichinho novo pode nascer sabendo um talento do último que se foi (uma de
  {petlegacy.MEMORY} opções)."""


def _arvore_nova() -> str:
    """A árvore nova (a v2 dos talentos, no ar desde a publicação de 21/12/2026), com os números de `petskills`."""
    if not petskills.ON:
        return ""
    stones = {b: [x for x in petskills.STONES.values() if x["build"] == b] for b in petskills.MENU}
    menu = "; ".join(f"{petpower.BUILDS[b].lower()}: " + ", ".join(petskills.SKILLS[k]["label"] for k in keys)
                     for b, keys in petskills.MENU.items())
    pedras = "; ".join(f"{petpower.BUILDS[b].lower()}: " + " e ".join(f"{x['label']} ({x['need']})" for x in xs) for b, xs in stones.items())
    fused = ", ".join(f"{petpower.TALENTS[o]['label'] if o in petpower.TALENTS else o} → {petpower.TALENTS[i]['label']}"
                      for o, i in pettalents.INTO.items())
    return f"""- **A árvore nova:** alguns talentos se juntaram ({fused}); o Aparo e o Alento Arcano saíram, e os pontos deles
  voltaram. Na troca, cada bichinho que tinha pontos ganhou **um refazer grátis**, uma vez na vida, que não gasta o elixir.
- **A faixa pessoal:** quem investe no crítico (o Certeiro) ou no alcance (o Olho de águia) alarga a própria faixa, então o
  talento rende mais para quem é daquele galho.
- **A trava de outro galho:** o grau III de um talento de outro galho pede {petskills.LOCK_NEED} pontos no galho dele.
- **As pedras-chave:** um grau só, que custa {petskills.STONE_COST} pontos e pede pontos no galho ({pedras}).
- **A habilidade da build:** com {petskills.NEED} pontos no galho de luta dele, o bichinho leva uma habilidade ({menu}).
  Ela gasta a garra e tem recarga; a rede decide a hora certa (a ocasião). Trocar é livre, na aba de talentos. Os talentos
  do galho viram o grau dela (o Letal deixa a Fúria mais forte, a Vastidão alarga o Meteoro). A garra guarda até
  {petskills.GARRA_TOP} poderes; o que passa disso só o Meteoro aproveita, num meteoro maior.
- **A sequência da Fúria:** {petskills.SKILLS["furia"]["hits"]} acertos seguidos no mesmo alvo. Qualquer erro zera a conta, de
  onde vier: a esquiva, a mira de longe, a tinta do Kraken e o golpe que passa pela Sombra sumida no escuro. A fúria já
  aberta segue: só trocar de alvo ou acabar a garra a encerram.
- **O protegido:** a habilidade segue a regra dele: o que é golpe não o fere, o que é estouro pega os vizinhos dele. O
  bestiário da defesa diz, na leva protegida, o que a habilidade do seu bichinho faz nele."""


def _lugares() -> str:
    region = sorted((p for p in pet.PLACES.values() if p.get("region")), key=lambda p: p["min"])
    valley = [pet.PLACES[k] for k in ("vulcao", "praia", "bosque", "pico", "gruta", "pedreira")]
    regions = "\n".join(f"- **{p['label']}** (nível {p['min']}): {p['teaser']}" for p in region)
    sets = _and([f"{pet.PLACES[k]['label']} ({v['build']})" for k, v in petgear.SETS.items()])
    return f"""\
O mapa tem o vale (o Rancho, a Praça, o Campo de treino, a Feira, a Arena, o Forte e os lugares de cada elemento) e a
fronteira, que abre com o nível dele. Ir de um lugar a outro não gasta energia.

- **Os lugares do elemento:** {_and([f"{p['label']} ({EL[p['element']]})" for p in valley])}. Cada um dá a comida do
  elemento dele.
{regions}

### Chat do Bichinho
Abra **Mais → Chat** ou toque em **Chat** junto da cena. Você pode ler sem bichinho ativo. Para escrever, escolha um
bichinho ou choque um ovo. A conversa mostra o nome e o retrato do bichinho que falou.
Digite **@** e pelo menos duas letras do nome de um bichinho de perfil público, **#** para um lugar ou **!** para um
chefão, e escolha uma sugestão. Os avisos de **Sistema** ficam em **Mais → Diário**, na página que você está usando. Veja as novidades em **Mais → Changelog**.
As mensagens mais recentes ficam no topo. As falas que você enviou aparecem à direita e as outras à esquerda.
Para mostrar um equipamento ou uma relíquia, toque em **Mencionar item** ou digite **%** e parte do nome.
Selecione uma peça sua, equipada ou guardada no baú, e envie. Quem tocar na menção abre a ficha atual da peça.
Se você apagar a mensagem ou a peça sair do baú, a ficha fica indisponível.

### A defesa
Todo lugar com monstrinhos tem a sua defesa: um tower defense sem fim que **anda sozinho**, uma rodada a cada
{_h(petdefense.LEVEL_TIME)}, por até {_h(petdefense.CAP)} sem ninguém olhar. Cada rodada passada é um nível a mais, e
cada nível rende experiência, moedas (até o nível {petdefense.COIN_TOP}), comida e, de vez em quando, pedra, néctar e
guaraná. De 10 em 10 níveis vem o **chefão da defesa**, que dá item.

- **Ao vivo, uma sala por lugar:** todo bichinho acordado no lugar luta na mesma rodada, de todas as contas, e todo mundo
  vê a mesma luta. Quem a sua conta não vê aparece sem nome. Cada conta tem o próprio nível em cada lugar.
- **O nível da sala:** a sala luta no nível mais alto entre as contas dela que ainda não pararam no muro. Quando ela
  vence, cada conta até esse nível sobe um, com o prêmio do próprio nível; quem está acima segura o dele. Um amigo forte
  leva você além do seu muro.
- **O objetivo da rodada:** na caça, proteja o Primeiro Ovo. A rodada acaba quando a leva cai ou o tempo passa. Para
  vencer, pelo menos um bichinho precisa ficar de pé e o número de monstros vivos precisa ficar dentro do limite da cena.
  O limite começa em {petdefense.HUNT_LIMIT} e usa a maior Defesa equipada entre os bichinhos de pé. Cada vaga a mais custa
  mais Defesa. Com 10 mil, o limite é {petdefense.hunt_limit(10_000, 100)}. Nas levas menores, vale no máximo metade da leva
  prevista. No Forte, cada monstrinho que chega tira vida do Ovo, e passa se sobrar vida.
- **O muro:** quando a sala não passa do seu nível, você **segura o recorde** e continua rendendo um pouco, e a sala desce
  para o próximo nível. Ela tenta o seu de novo quando muda quem está nela e, com a mesma sala, a cada
  {petdefense.WALL_RETRY} rodadas, para o treino e o item novo valerem.
- **Quem ajuda:** cada nível de outra conta em que seu bichinho estava na sala rende uma moeda (até
  {petdefense.ASSIST_DAY} por dia em cada lugar de cada amigo).
- **Berrante de reforço:** no muro, use **Chamar reforços** na Defesa. Podem vir até {petdefense.HELPERS} amigos de laço
  Parceiros ou maior. Cada um pausa a própria defesa e luta na sala até você vencer {petcall.REINFORCE_LEVELS} níveis
  ou passar {_n(petcall.REINFORCE_TIME / 60)} minutos. Você pode dispensar os reforços e cada amigo pode voltar antes.
  A ida e a volta de quem foi chamado ficam nos Diários.
- **O troféu da Arena:** com o campeão do dia na sala, a cada {petdefense.TROPHY_EVERY} rodadas vencidas cada conta que
  venceu sobe um nível a mais.
- **Os tipos de mapa:** na caça ({_and([pet.PLACES[p]['label'] for p in petdefense.SURVIVAL])}), os monstrinhos vêm de
  todo lado atrás do Primeiro Ovo e mordem o time. No Forte, eles vêm pelos quatro caminhos e mordem o Ovo. A conta que
  dá o nível da sala arruma quem fica em cada posto do Forte.
- **Alvo protegido:** nas levas a partir do nível {petdefense.PROTECTED[-1][0]}, alguns monstrinhos bloqueiam o próprio
  elemento. O humor da rede decide quantas vezes o bichinho insiste. Depois, se houver outro alvo ao alcance, pode
  mudar o ataque. Um combo ou um poder que acerta outros inimigos na área ainda pode aproveitar o alvo original. O
  protegido do elemento do seu bichinho não sente o golpe nem o poder dele: se ninguém de outro elemento o derrubar, ele
  passa. "Os monstrinhos daqui", na defesa, diz qual é o seu, e o porquê do muro diz quantos passaram na última tentativa
  (`wall.shut_out` em `GET /api/pet/defense`).
- **O chefão no lugar:** enquanto um chefão luta lá, as levas param e voltam quando ele sai.
- **Os marcos:** {_and([_n(m) for m in petdefense.MILESTONES])} em cada lugar dão uma peça a resgatar.
- **Os baús:** o prêmio da defesa e dos chefões já está no bolso; o baú no chão mostra o que veio. Abra de vez em
  quando: ele some depois de aberto.

### O conjunto de cada lugar
O item que cai na defesa ou no covil de um lugar é do **conjunto** dele (o da Noite da Arena sai de um conjunto sorteado),
e 2, 4 e 6 peças do mesmo conjunto vestidas dão bônus. O conjunto segue o estilo do lugar, não o elemento: {sets}.

### O boletim
O diário traz, a cada hora, o **boletim**: na defesa, as rodadas passadas, as que pararam no seu muro (com o porquê das
tentativas: o time todo caiu, ou as vidas do Ovo acabaram, e em quantos segundos), as que a sala lutou no nível de outra
conta sem mexer no seu, os monstrinhos que passaram e o que rendeu; no chefão, o dano e as quedas; na Arena, os pontos.
É o retorno do que você mudou."""


def _equipamento() -> str:
    kinds = _and([f"{k['label'].lower()} ({k['part'].lower()}, {ST[k['stat']].lower()})" for k in petgear.KINDS.values()])
    rar = _and([r["label"].lower() for r in petgear.RARITIES.values()])
    chance = _and([f"+{lvl} {_pct(c)}" for lvl, c in sorted(petgear.REFINE_CHANCE.items()) if lvl < petgear.REFINE_BREAK])
    same = [lvl for lvl in petgear.REFINE_LUCK if lvl > 15]  # do +15 em diante, a mesma linha
    luck = "\n".join(f"| {f'+{lvl} ao +{same[-1]}' if lvl == 15 else f'+{lvl}'} | {_pct(petgear.chance(lvl))} | {wait + 1}ª | {_n(round(step * 100))} pontos | {petgear.sure_at(lvl)}ª |"
                     for lvl, (_base, wait, step) in petgear.REFINE_LUCK.items() if lvl <= 15)
    po = _and([f"{petgear.RARITIES[r]['label'].lower()} {petgear.PO[r]}" for r in petgear.PO])
    cube = _and([f"{petgear.RARITIES[r]['label'].lower()} {c}" for r, c in petgear.CUBE_COST.items()])
    chests = _and([f"{n} lugares (ateliê {lvl}, {_n(price)} moedas)" for n, (lvl, price) in petshop.CHESTS.items()])
    lend, lo, hi = petgear.PCT["lendario"], min(petgear.QUALITY.values()), max(petgear.QUALITY.values())
    quals = _and([f"{q} (×{str(k).replace('.', ',')})" for q, k in petgear.QUALITY.items()])
    born = len(petgear.QUALITY) ** 4
    assim = "; ".join(f"no {to}, {_n(c['po'])} de pó e {_n(c['coins'])} moedas" for to in petgear.ASSIM_UNITS
                      for c in [petgear.assimilate_cost(False, to)]) + f" (nas outras forças; na principal, o dobro), e sempre {petgear.ASSIM_CRYSTALS} cristais"
    return f"""\
Seis tipos, um em cada parte do corpo: {kinds}. Cinco raridades: {rar}. O item multiplica o golpe e amplia as forças
treinadas; os seis tipos pesam igual, então suba todos e não só um. O item do mesmo elemento dele rende
{_pct(petgear.MATCH - 1)} a mais.

### A qualidade do lendário
Cada atributo do lendário (a força principal e as três a mais) nasce com uma **qualidade**: {quals}, todas com a mesma
chance. Ela multiplica o bônus do atributo: na principal, de {_pct(lend * lo)} a {_pct(lend * hi)} das forças treinadas
(o 50 é os {_pct(lend)} de sempre); nas outras, a metade. O refino soma por cima do valor com a qualidade. A qualidade
geral é a média dos atributos, e a peça com todos no 100 é **perfeita** (nasce assim 1 vez em {born}). O lendário achado
antes de 07/12/2026 tem 50 em todos. O épico que vira lendário no cubo também sorteia.

### De onde vêm
O chefão da defesa (de 10 em 10 níveis), o covil, o chefão de evento, a Reunião, as pipelines e o ferreiro da feira. O
item nasce no máximo em {petgear.CAP_K} vezes o nível do bichinho. A cada {petgear.PITY} itens de chefão sem nenhum
épico, vem um épico.

### Melhorar
- **Forjar (refinar):** do +1 ao +{petgear.REFINE_MAX}. Cada + soma {_pct(petgear.REFINE_STAT)} no bônus das forças do item
  (o poder do item vem só do nível). Até o +{petgear.REFINE_SAFE} nunca falha; depois, a chance é
  {chance}, e do +{petgear.REFINE_BREAK} em diante segue a tabela da garantia, abaixo. Do +6 ao +9 a falha volta um; do +{petgear.REFINE_BREAK} em diante, a falha pode **partir o item**
  ({_pct(petgear.BREAK)} das vezes), a não ser com a **pedra de proteção**. Cada + pede pó. Do +{petgear.REGRESS_FROM} em diante,
  dá para marcar **"Não voltar"**: se falhar, tantas pedras de
  proteção quanto o + que se tenta (o +{petgear.REGRESS_FROM}, {petgear.REGRESS_FROM}; o +{petgear.REFINE_MAX}, {petgear.REFINE_MAX}) seguram o + de agora (só se gastam na falha).
- **A garantia da forja:** do +{petgear.REFINE_BREAK} em diante, cada item se lembra das falhas que teve em cada +. Depois de
  algumas, a chance sobe a cada nova falha, até ser certa. A conta não se perde se o item volta, e zera quando ele acerta
  aquele +. Se o item se parte, ela vai junto. A página mostra as falhas e a chance de agora:

| O + que se tenta | A chance no começo | Sobe a partir da falha | Cada falha soma | Certa na tentativa |
|---|---|---|---|---|
{luck}

- **Elevar:** o item sobe para o nível de um comum, incomum ou raro mais alto do baú, que some. O refino, o efeito e o
  conjunto ficam. Pede pó e moedas.
- **Cubo:** três do mesmo tipo e raridade viram a raridade seguinte. Cristais: {cube}.
- **Assimilar (só o lendário):** um lendário do mesmo tipo, fora de uso, **some**, e a qualidade de um atributo dele passa
  para o mesmo atributo do seu, se for maior. Você escolhe o doador e o atributo; o resto da peça (nível, refino, efeito,
  pedra, conjunto) fica igual, e não falha. Pede pó, moedas e cristais, mais quanto mais alta a qualidade de chegada (a
  força principal pede o dobro): {assim}.
- **Efeito:** troca o efeito único de um item por {petlegacy.EFFECT_COST} cristais.
- **Trocar a pedra (só o lendário):** a pedra é o elemento do item: ela dá os {_pct(petgear.MATCH - 1)} a mais e liga a
  **ressonância** do único no bichinho do mesmo elemento. O único continua o mesmo. A pedra nova **sai sorteada** entre
  as outras cinco. Cada tentativa gasta {petgear.GEM_FOOD} da comida rara do elemento da pedra **de agora** (a do bichinho
  ativo), {petgear.GEM_CRYSTALS} cristais e moedas, e dá certo {_pct(petgear.REFINE_CHANCE[petgear.REFINE_BREAK])} das vezes. Na falha, o item **se parte**
  {_pct(petgear.BREAK)} das vezes, a não ser com **{petgear.GEM_GUARD} pedras de proteção**, gastas na tentativa.
- **Relíquia:** cada chefão tem a sua; ela sobe até {petgear.STARS_MAX} estrelas com os fragmentos dele
  ({_n(petgear.STAR_FRAG)} vezes as estrelas que ela já tem por estrela).
- **Desmontar:** vira moedas e pó ({po} de pó pela raridade). O item refinado devolve só metade do pó do refino.

### O baú
Cabem {petgear.CHEST} itens guardados (o que um bichinho está vestindo não ocupa lugar; tirar o item pode passar do limite); o ateliê vende baús maiores: {chests}. No nível 10 do ateliê, o prêmio **Baú Dobrado** dobra o que o baú for (o de 140 vira 280). **Com o baú cheio**, o item novo entra no lugar do
pior guardado de raridade menor (o épico tira um raro, o raro tira um incomum ou comum): o de raridade mais baixa,
depois o de nível mais baixo, que ninguém veste, sem refino e que não é relíquia. Sem nenhum assim, o novo é desmontado.
O desmanche paga as moedas e o pó de sempre. O lendário garantido da Reunião e o da Rainha entram mesmo cheio. **O que
virou pó aparece pelo nome** no boletim da hora (no Diário) e no baú do lugar, com "que estava guardado" quando era um
item seu que saiu para o novo entrar. Refine o que quer guardar: o item refinado nunca sai sozinho.

### Os equipamentos salvos
Até {pet.LOADOUTS} conjuntos salvos, para trocar tudo de uma vez (um para a defesa, outro para a Arena). Os moradores do
rancho também vestem itens; cada item fica num bichinho só."""


def _feira() -> str:
    stalls = []
    for key in petshop.SHOPS:
        s = pet.STALLS[key]
        opens = "; ".join(f"no {lvl}, {text}" for lvl, text in sorted(petshop.UNLOCKS.get(key, {}).items()))
        stalls.append(f"- **{s['label']}** ({s['who']}): {s['text']}" + (f" O que cada nível abre: {opens}." if opens else ""))
    stalls = "\n".join(stalls)
    mat = {k: v[2] for k, v in petshop.MATERIAL.items() if v}
    return f"""\
Só se compra com ele **na Feira** (ir não gasta energia). Toque numa barraca para ver o que ela tem. Se ele ficar
{pet.MARKET_IDLE // 60} minutos sem comprar, volta sozinho para onde estava (dormindo, ele volta quando acordar). Cada
compra recomeça a contagem.

{stalls}

### Subir as barracas
Cada barraca sobe até o nível {petshop.TOP}, pagando moedas ({_and([f"{_n(c)} no {lvl}" for lvl, c in list(petshop.COINS.items())[:3]])}
… até {_n(petshop.COINS[petshop.TOP])} no {petshop.TOP}) e um material: o ferreiro pede {mat['ferreiro']}, a quitanda,
{mat['quitanda']}, e o boticário, {mat['boticario']}. O nível da barraca vai até um a cada {petshop.CAP_EVERY} níveis do
bichinho. As barracas são da conta: valem para os próximos bichinhos também.

### O ferreiro
O estoque muda todo dia ({petgear.STOCK} itens, do tamanho dele); o lendário não se vende. O nível de cada item parte do
que o bichinho veste no mesmo lugar: uns {_pct(petshop.SMITH_UP)} passam (a seta verde ▲), e os outros ficam entre
{_pct(petshop.SMITH_LOW)} do vestido e ele; na encomenda, {_pct(petshop.ORDER_UP)} passam. O lugar vazio sempre ganha a seta.
O ferreiro não faz item acima do recorde da defesa da conta mais {_pct(petshop.SMITH_MARGIN - 1)} (no mínimo
{petshop.SMITH_SLACK} níveis acima), nem acima do teto do bichinho: o estoque, a encomenda e a aposta. O item mais alto vem
da defesa e do covil. O {petshop.BERRANTE_LABEL} sai daqui
({_n(petshop.BERRANTE_PRICE)} moedas, um por semana). No nível {petshop.RANCH_HORN_LEVEL}, ele vende o {petshop.RANCH_HORN_LABEL}
({_n(petshop.RANCH_HORN_PRICE)} moedas, um por semana). O ferreiro também vende um Berrante de reforço e um Berrante de comando por dia, a
{_n(petshop.HORNS['berrante_reforco'][1])} moedas cada. Antes de comprar pelo nível,
confira no treinador: o item sem efeito costuma valer menos que o épico que você já tem."""


def _chefoes() -> str:
    bosses = "\n".join(f"- **{b['label']}** ({pet.PLACES[p]['label']}{', ' + EL[b['element']] if b.get('element') else ''}): "
                       f"{b['text']} Defesa na luta solta: {petreunion.defense_kind(b['key'])}. "
                       f"Momento, {petdefense.MOMENTS[b['key']]['label']}: passa {petdefense.ANSWERS[petdefense.MOMENTS[b['key']]['answer']]} "
                       f"e acaba antes com {petdefense.moment_end(b['key'])}. "
                       f"Relíquia: {petgear.RELICS[b['key']]['label']} ({petgear.RELICS[b['key']]['build']})."
                       for p, b in petdefense.BOSSES.items())
    answers = _and(list(petdefense.ANSWERS.values()))
    defense = _and([f"o **{k}** {v}" for k, v in petreunion.DEFENSE_KINDS.items()])
    return f"""\
Há quatro jeitos de enfrentar os chefões: o de **evento** (vem sozinho), o do **covil** (você chama), a **Rainha das
Doze** (só na Reunião, pela oferenda) e a **Reunião dos Filhos** (seção própria). Em todos, quem está no lugar bate junto, e o prêmio vem pela
**participação**, logo depois da queda (no sino e no baú do lugar): a luta ao vivo já conta a de todos quando ele cai. No mesmo
segundo ele sai do mapa e o lugar fica livre: dá para chamar o covil ou tocar a trombeta logo em seguida, mesmo
que a hora dele ainda não tenha acabado.

**O relato:** junto com o prêmio, o diário de cada um que lutou conta a luta inteira: quando começou (e quem chamou, no
covil), a hora da queda e o tempo de luta (ou com quanta vida o chefão foi embora), quantos bichinhos lutaram, quem mais
participou, quem mais caiu, quem mais fez combos e a sua parte.

**A participação:** o prêmio de cada chefão se divide em três fatias. {_pct(1 - petlive.PART_HELD - petlive.PART_AID)} pelo
**dano**, {_pct(petlive.PART_HELD)} pelo que cada um **segurou** (o golpe do chefão que veio no bichinho enquanto ele era o
alvo do chefão, do tamanho que veio, até a vida inteira dele: o que ele levou no lugar de um amigo; a Provocação puxa o
chefão) e {_pct(petlive.PART_AID)} pelo que cada um **ajudou** (a cura, a bolha, o ombro e a abertura do suporte), cada fatia
dividida pela parte de cada um nela. A fatia em que ninguém entrou volta para o dano. O que segurou e ajudou vale, junto, no
máximo a parte média da sala (um prêmio dividido pelo número de contas): quem só aguenta, sem bater, não leva mais que quem
bate. O total pago é o mesmo; só a divisão muda.

**A luta é ao vivo e a mesma para todos:** cada rodada ({_h(petdefense.LEVEL_TIME)}) é uma só para quem está no lugar, e
todo mundo vê a mesma cena. Quem chega no meio da rodada entra no segundo seguinte, quem vai embora sai, e o que já
passou não muda. Os bichinhos de quem você não segue (e que não têm o perfil aberto) lutam junto, sem nome.

**O bichinho luta como na Arena:** o crítico pelas mesmas faixas (o que atravessa passa pela defesa e pela guarda do chefão),
a guarda sem teto, o segundo elemento na roda, a mesma chance de acertar (de longe erra mais), a mesma sorte no dano do golpe,
e o poder, quando sai, toma o lugar do golpe. O que muda é o chefão: o jeito, os golpes e a defesa de cada um.

{bosses}

### O chefão de evento
A cada {_h(petdefense.BOSS_EVERY)} um chefão aparece num lugar do mapa e fica até {_h(petdefense.BOSS_STAY)} ou até cair.
Todo domingo à noite, na Hora dos Chefes, vêm todos de uma vez, cada um no lugar dele (a seção dela conta como funciona).
**Lugares → Eventos** mostra onde ele está agora e onde vem nos próximos sete dias, com a Trombeta, a Reunião, a Noite da Arena, a Hora dos Chefes e os
chefões chamados no covil que estão no campo. O que tem o selo **Experimental** é uma sessão da equipe para validar o jogo: a
potência dela pode deixar o chefão mais forte ou mais fraco, e o prêmio sai igual.
Quando ele visita a fronteira, ela abre para quem ainda não tem o nível. Basta ir ao lugar e ficar: todo bichinho
acordado lá entra na luta. Ela é a **luta solta**, a mesma da Reunião: cada um anda pelo campo, na distância que a
personalidade dele escolhe, e o chefão anda pelo papel dele (o Escudo segura e chama todos para perto, o Curandeiro se cura
à vista, o Golpe caça quem mais bate). Aos {_n(petdefense.MOMENT_FIRST)} segundos e depois de
{_n(petdefense.MOMENT_EVERY)} em {_n(petdefense.MOMENT_EVERY)} ele faz o **momento** dele, e a resposta certa passa e o
encerra antes do tempo (a lista acima diz como). As respostas: {answers}. Quando ele sai de cena de verdade (a
Ave-trovão no alto, o Escorpião-rei enterrado para quem não vence a Brasa, o Devorador no escuro), ninguém bate nele e a garra
não enche nele: o bichinho bate em outro alvo, se houver (a cria, o outro irmão), ou espera pronto até ele voltar. Quem só se
protege (a casca, a tinta, a raiz, a ninhada, o escuro da Sombra) está ali: o golpe sai, a garra enche e o bloqueio segura. Na Gosmatriz, na Sombra e no Sapo-rei, o momento
da luta solta é o golpe da lore deles (a ninhada, o escuro, a língua). Cada terço da vida que ele perde o deixa mais bravo (bate mais forte e mais depressa). Cada um tem a
defesa dele, a mesma conta da arena (a lista acima diz qual): {defense}. Ele também bate: quem cai fica
{_n(petreunion.DOWN)} segundos fora e volta. Os primeiros minutos contam: com o time forte no lugar, ele cai depressa.

**O prêmio**, para quem bateu, sai na queda. Enquanto o chefão está no lugar, as levas param, e as moedas pagam essa
defesa parada: as do seu recorde no lugar do evento (o maior nível que você venceu lá, mais o começo da fronteira; do nível
{_n(petdefense.COIN_TOP)} em diante, {_n(petdefense.defense_hour(petdefense.COIN_TOP))} moedas por hora) pelo tempo em que
ele ficou no lugar, da chegada à queda. Você leva {_pct(petdefense.EVENT_FIXED)} delas garantidas e o resto pela sua parte
justa do dano (a sua parte vezes quantas contas bateram): quem fez a parte dele leva a defesa inteira que ficou parada.
Com quatro contas, 12% do dano e o chefão de pé por 40 minutos no recorde {_n(petdefense.COIN_TOP)},
{_n(petdefense.event_prize(petdefense.COIN_TOP, .12, 2400, 4)["coins"])} moedas. A experiência vai de
{_n(round(petdefense.EVENT_XP * petdefense.EVENT_FIXED))} a {_n(petdefense.EVENT_XP)}, pela mesma parte. As moedas nunca
ficam abaixo de {_n(petdefense.EVENT_FLOOR[0])} + {_n(petdefense.EVENT_FLOOR[1])} × a sua parte. Vêm também um bolo de
festa, uma cápsula da máquina do rancho, uma pedra de proteção, os fragmentos da relíquia dele (3 + 12 × a sua parte) e,
na primeira vez, o visual do chefão.

**O Berrante de laço** chama os bichinhos dos amigos de laço (Parceiros ou mais) para o chefão de evento. A prévia mostra quem
viria e se o time derruba; é tudo ou nada, e eles voltam sozinhos no fim.

**O {petshop.RANCH_HORN_LABEL}** (**Chamar o rancho**, ao lado do Chamar amigos) leva até {petdefense.HELPERS} moradores do seu
rancho para o chefão onde o seu está: o de evento, o chamado do covil, a Rainha ou a Reunião. Cada morador luta como um amigo
chamado, com a parte dele, e conta na regra da multidão. O prêmio é o da sua conta, um só. O ofício dele para enquanto luta, e
ele volta sozinho no fim (ou quando você o tira, no painel Bichinhos do Rancho). Na Reunião dos Filhos e na Rainha das Doze, a
prévia dos dois berrantes não diz se o time vence.

### A Grande Ruptura
Em **Lugares → Eventos**, a próxima Ruptura aparece na lista de eventos por data antes da prévia. As cinco frentes sorteadas aparecem na agenda
e no mapa 48 horas antes. O sino avisa na última hora.
A edição semanal começa quarta-feira às 20h, no horário de Brasília, quando há espaço na agenda.

Há 40 minutos para vencer 15 levas em cada frente e derrubar o chefão corrompido do último lugar. Os bichinhos
acordados no mapa lutam com a força nivelada, como no chefão de evento. A leva fecha ao resolver o combate, com teto
de 100 segundos. O resultado já conta, e a próxima leva começa três segundos depois. Se a frente estiver vazia, o
primeiro defensor abre a leva inteira quando chegar. Quem chega durante um combate já em curso ajuda, e conta para
o baú a partir da primeira leva em que contribui do início ao fim.

Cada vitória soma um ponto global de corrupção. Purificar uma frente soma mais oito pontos globais e manda um pulso
de 20 ao lugar ligado, se ainda estiver em pé. As próximas levas das frentes abertas recebem 10% mais inimigos por frente
purificada, até 30%. A última tem 50% mais inimigos, recebe-os mais juntos e ativa a reação local. Ela também multiplica
por 2,4 a vida que os inimigos teriam com a corrupção corrente. O mapa mostra os vínculos e os limiares. Com pelo menos
13 vitórias, a maioria dos defensores pode votar para adiar a última leva em ciclos de 100 segundos, até três vezes.

Desde a prévia, a agenda em **Eventos** aceita a **escalação**: a ordem das frentes para o seu bichinho ativo. Quando a
Ruptura começa, ele vai sozinho para a primeira frente da ordem que ainda não foi purificada, acordando se estiver
dormindo. Você pode mudá-lo de lugar quando quiser. Quando a frente onde ele está é purificada, ele volta a seguir a ordem
e vai para a primeira que ainda está aberta. Se todas as frentes da ordem já tiverem sido purificadas, ele fica onde está.
Mudar a ordem durante a Ruptura não tira o bichinho de uma frente ainda aberta: a ordem nova vale a partir da próxima purificação.

Abra o relatório em **Eventos** para ver o pódio, tocar nos participantes e consultar destaques, ordem, pulsos e o seu
baú. Para se classificar, contribua em pelo
menos três levas inteiras. Cada leva vencida com contribuição vale um ponto, e cada terço do chefão com contribuição
vale mais um. Na vitória, cada classificado ganha 30 comidas raras ligadas ao chefão final, dez de cada outra,
dois remédios e dois açaís. O primeiro recebe seis de cada consumível e o segundo e o terceiro recebem quatro.
Se a Praça for a última, a rara em destaque é sorteada na prévia. Um equipamento lendário é sorteado entre todos
os classificados. Se o tempo acabar, o baú dá dois remédios e, com pelo menos 45 levas vencidas pelo grupo, duas
comidas raras. Os baús ficam na Praça.

Por 24 horas, a última frente de uma vitória rende mais 10% de moedas e pó na Defesa e no Covil. As frentes que
permanecerem corrompidas após o prazo rendem 5% a menos nesse período.

### O covil
Chame o chefão do lugar onde ele está, num **grau** (I, II, III… sem fim). Ele chega no campo e fica
{_h(petlair.STAY)}; quem está no lugar bate junto. A luta é a luta solta do chefão de evento (o momento, a fúria, a
defesa dele), e cada bichinho entra **de verdade**, com a força da defesa (o item pesa inteiro, como no muro). Quem cresce
com o grau é o chefão: a vida, o golpe e a carapaça dele. Abaixo do grau, o seu bichinho tira pouco e cai mais; acima,
derruba depressa. O jeito do chefão é o mesmo em todo grau, e a vida do grau não segue a força de ninguém. O chamado custa comida: {petlair.COMMON_FOOD} da comida comum do lugar
e a rara do elemento do chefão ({petlair.rare_food(1)} no grau I, {petlair.rare_food(petlair.x_tier())} no
{petlair.roman(petlair.x_tier())}, {petlair.rare_food(246)} no 246; a Gosmatriz come biscoito e qualquer rara). Vencer abre o
grau seguinte. Cada grau tem {petlair.STEP} níveis de defesa a mais que o anterior: uns duas vezes a vida, o golpe e a
carapaça dele.

- **Bolo de festa:** faltou rara? Ligue **Completar com bolo**, ao lado do custo. Cada rara que falta vale
  {petlair.CAKE_PER_RARE} bolos, sem limite, inclusive no salto. O bolo só sai se faltar rara e não cobre a comida comum.
- **O salto:** chame até {petlair.JUMP} graus acima do seu melhor de uma vez. O chamado come a comida de cada grau do
  caminho e, se o chefão cair, paga o prêmio de cada um, como se você os tivesse vencido um a um, numa arca só. Se ele não
  cair na hora, a comida de todos os graus foi gasta.

- **O prêmio grande** (item do grau, pó, pedra, relíquia, a chance de um ovo do elemento dele, fragmentos) vem na
  primeira vitória da semana em cada grau perto do seu melhor. A repetida do seu melhor grau dá item, pó e moedas.
  O equipamento sai com {petlair.GEAR_PERCENT}% do nível de defesa do grau, até o teto do seu bichinho, em qualquer lugar.
- **A experiência** sai só na primeira vez que você vence cada grau, cresce com ele e para de crescer no
  {petlair.roman(petlair.x_tier())}: no máximo {petlair.prize(petlair.x_tier(), petlair.NEW_PART)["xp"]} por grau. Repetir
  um grau já vencido não dá experiência.
- **Subir paga mais que repetir.** O grau novo (ainda não vencido) paga {_pct(petlair.NEW_PART)} do prêmio grande
  inteiro: o pó, os fragmentos, as moedas, a experiência e a chance do item. O grau já vencido (repetir o seu melhor, ou a
  primeira vitória da semana nos graus da beira) paga a metade disso, {_pct(petlair.REPEAT_PART)}, e os fragmentos de
  sempre. A pedra, a relíquia e o ovo (o bônus da semana) saem com {_pct(petlair.week_odds(False))} da chance cheia no grau já
  vencido e {_pct(petlair.week_odds(True))} no grau novo, então abrir um grau novo nunca vale menos que repetir. A comida do grau novo é {_pct(petlair.COST_PART)} da de um chamado;
  depois de vencido, ele come a comida inteira. Do grau 11 em diante, o número vem em algarismos.
- **Os fragmentos** do grau já vencido só vêm nos {petlair.FRAG_CALLS} primeiros chamados do dia de cada chefão.
- **Pela sua participação:** quem chama leva {_pct(petlair.SHARE_FIXED)} do prêmio garantido e o resto pela
  participação do bichinho na luta: o pó, os fragmentos, as moedas, a experiência e a chance do item, da pedra, da relíquia e do
  ovo. Com 0% da participação, metade; com toda ela, o prêmio inteiro. No salto, a parte vale para cada grau do caminho.
- Quem ajudou leva fragmentos pela participação e pó: o de um chamado do grau vezes {_n(petlair.HELP_PO[0])} (estar lá) mais
  {_n(petlair.HELP_PO[1])} × a sua parte, nos mesmos chamados que dão os fragmentos. A vida dele cai a soma do que cada
  bichinho tirou, uma vez só.
- Chame com o time forte no lugar: sozinho, o chefão pode ficar de pé a hora inteira.

### A Rainha das Doze
A Rainha não se chama avulsa: ela vem só na Reunião dos Filhos, pela **oferenda** das doze relíquias de chefão na
{petgear.STARS_MAX}ª estrela (veja a Reunião). Ela fica
{_h(petlair.QUEEN_STAY)} em três fases, cada uma na forma de um chefão: a cada terço da vida perdido, outra cabeça vai
para a frente. A luta é a luta solta, e cada bichinho luta como na Arena: as forças e os itens de verdade, com o Poder dos
itens. Ela luta como o chefão da forma (o papel, o golpe, o momento e a defesa dele), mas o golpe tem o tamanho dela, não o da
sala: dói até no tanque de nível alto, e quem não é tanque nem tem muita vida cai (e volta em {_n(petreunion.DOWN)} segundos).
Cada conta tira da vida dela pela conta côncava do chefão de evento, e as partes se somam: quem bate mais tira mais, sem
decidir sozinho; o time inteiro conta. **A cabeça nova** entra presa no momento do filho dela: um momento atrás do outro, sem
descanso, e imune ao elemento da forma (o combo com ele não pega, nem o golpe e o poder de quem é dele). Bater muito não a
abre: ela só cansa quando o time dá a resposta daquele momento (a da lista dos chefões; a Gosmatriz, a Sombra e o Sapo-rei,
que no chefão de evento usam o golpe da lore no lugar do momento, aqui fazem o momento deles: a ninhada, o apagão e a língua),
ou depois de {_h(petdefense.QUEEN_IMMUNE)} na frente.
Cansada, fica exposta, sem a imunidade e com o momento no ritmo de sempre, até perder o terço dela. Leve a resposta de cada
cabeça: na Reunião, a ordem se sabe antes. A vida dela sai das três cabeças da noite (a que leva mais para cansar, como a
Gosmatriz, deixa menos vida), nunca do tamanho da sala: um time mais forte derruba antes, e um fraco não derruba. Quem ofereceu as relíquias leva, se ela cair, um lendário, {petlair.QUEEN_FRAGS} fragmentos dela,
{petlair.QUEEN_CRYSTALS} cristais, o pó de {petlair.QUEEN_PO_CALLS} chamados do covil no seu melhor grau, um ovo lendário
garantido e {_pct(petlair.QUEEN_RELIC)} de chance de uma das três relíquias lendárias (só dela); na
{petlair.QUEEN_PITY}ª vitória seguida sem ela, a relíquia vem garantida, uma que você ainda não tem. Quem lutou leva o
prêmio da fase 2 (na Reunião, abaixo)."""


def _hora() -> str:
    n = len(pethora.places())
    full = round(1 / pethora.EGG_STEP)
    return f"""Todo domingo, das {pethora.HOUR}h à meia-noite (horário de Brasília), é a **Hora dos Chefes**: os {n} chefões de evento
chegam juntos, cada um no lugar dele (a fronteira também, e ela abre para quem ainda não tem o nível), e ficam as
{_h(pethora.STAY)} da Hora ou até cair. Cada um é o chefão de evento de sempre, nivelado, com os golpes e o momento dele, e
paga a quem bateu o prêmio de sempre do chefão de evento. O chefão de evento comum que cairia nessa janela não vem.

**A preparação:** dois dias antes, a Hora aparece em **Lugares → Eventos**, com os {n} chefões e os lugares, e a rota abre.
Monte a rota do ativo: a ordem dos lugares em que você quer que ele bata. Na hora, ele acorda, sai sozinho de onde estiver e vai ao
primeiro chefão de pé da rota; quando ele cai, vai ao próximo; quando a rota acaba (ou a Hora), volta para onde estava (ou
para o rancho, se o lugar não abre mais para ele). Mandar o ativo para outro lugar com a mão durante a Hora tira a rota: ele
fica onde você deixar. Uma hora antes, o aviso chega no sino.

**Dividir a sala é o jogo:** a regra da multidão vale em cada lugar, então o time espalhado derruba mais chefões nas três
horas do que todo mundo junto num só.

**A recompensa:** quando a Hora acaba (ou quando o último cai), quem bateu em algum chefão que caiu leva o **baú da Hora**,
na Praça: {petreunion.COINS[0]} moedas mais até {petreunion.COINS[1]} pela participação da conta na Hora inteira, o pó de
meio chamado do covil no grau do seu recorde mais o da parte, e uma pedra de proteção (as moedas nunca ficam abaixo de
{_n(petnoite.FLOOR)} vez o que a defesa da conta daria nas três horas). Cada chefão que caiu com a sua conta batendo vale
{_pct(pethora.EGG_STEP)} de chance de um ovo do raro para cima, com um cristal de memória: {full} quedas, o ovo é certo. Um item
é sorteado entre quem bateu, com o peso das quedas; se todos os {n} chefões caírem (a **Hora cheia**, a meta de todos
juntos), ele sai lendário."""


def _reuniao() -> str:
    roles = "\n".join(f"- **{r['label']}:** {r['text']}" for r in petreunion.ROLES.values())
    return f"""\
Toda **terça, das {petreunion.HOUR}h às {petreunion.HOUR + int(petreunion.STAY // 3600)}h**, três filhos da Rainha descem juntos, um de cada papel, no lugar do
chefão de evento daquela hora. O mapa mostra o selo com a contagem {_h(petreunion.TEASE)} antes, e o sino avisa
{_h(petreunion.WARN)} antes. Na terça, os chefões de evento das {petreunion.HOUR}h e das 22h não vêm: a janela vai até o fim
mais tarde da Rainha.

A Reunião de terça pode ter duas fases. A **Rainha das Doze** só vem com a **oferenda**: uma conta com as doze relíquias de
chefão na {petgear.STARS_MAX}ª estrela as oferece na tela da Reunião (o botão **Oferecer as doze relíquias**), do selo no mapa
até a queda do último filho. Uma oferenda por Reunião: a primeira vale, e o sino e o celular de todos avisam quem ofereceu.
Nada é gasto na hora: as doze só vão com a Rainha se ela cair; se ela não descer ou for embora de pé, a conta não perde nada
(e, se faltar uma das doze na hora, nada é gasto e ela não desce, ou o prêmio de quem ofereceu não sai). Sem oferenda, a
terça é a Reunião dos três de sempre, e o ovo da Reunião abre na hora.

Com a oferenda, se os três caírem dentro da janela, a **Rainha das Doze** desce no mesmo lugar
{_h(petreunion.PREP)} depois (o sino e o celular avisam a hora e a ordem das cabeças) e fica {_h(petlair.QUEEN_STAY)}. As três
cabeças dela são os três filhos da noite, na ordem em que caíram: a primeira a cair é a primeira cabeça. A luta é a da Rainha
das Doze (veja acima), e cada cabeça entra sem fúria. Se algum filho estiver de pé no fim da janela, a Rainha não desce. Quem veio de fora para a Reunião (pela fronteira
ou pelo Berrante de laço) fica também para a Rainha e volta quando ela cai ou vai embora.

Nas sessões experimentais chamadas pelo painel, a equipe escolhe se a Rainha vem depois dos três (lá, a escolha vale como a
oferenda, sem relíquia).

{roles}

Cada bichinho luta como na Arena: as forças e os itens de verdade, com o Poder dos itens. O dano de cada um nos irmãos entra
pela conta côncava do chefão de evento: quem bate mais tira mais, sem decidir sozinho, e a Reunião não depende de uma conta só.
O poder estoura ao redor do irmão mirado e também causa dano aos irmãos e às crias dentro da área.

### A escalação
Do selo no mapa até o fim, o cartão da Reunião (no lugar dela, em **Lugares**) tem o botão **Escalar**, ao lado da oferenda e
do foco. Escalado, o seu bichinho ativo vai sozinho para o lugar da Reunião quando ela começa, de onde estiver: dormindo, ele
acorda; numa expedição, vai quando voltar; escalado com a Reunião em andamento, vai na hora. O lugar da fronteira que ainda
não abriu para ele abre como na ida à mão, e ele volta para onde estava quando a Reunião acabar. O jogo o leva uma vez só: se
você o mudar de lugar depois, vale a sua escolha. A escalação vale para uma Reunião; na seguinte, escale de novo.

### O foco
Cada conta escolhe em quem os seus batem: **Escudo**, **Curandeiro**, **Golpe** ou **Automático** (a personalidade
decide). Derrubar o Escudo e o Curandeiro primeiro tira a proteção dos outros. Quem cai volta em
{_n(petreunion.DOWN)} segundos. A troca vale do segundo seguinte em diante: o que já passou na rodada fica como foi.

Na aba **Defesa**, use o **Berrante de comando** enquanto houver dois ou mais irmãos vivos. Todos na luta miram no irmão
escolhido, inclusive quem entrar depois. Quem tocou pode trocar ou liberar o alvo sem gastar outro berrante. Quando o
alvo cai ou o foco é liberado, cada bichinho volta a escolher com a preferência da sua conta.

### O prêmio
Tudo vem num baú só, o da Reunião, logo depois da queda do último irmão (se algum ficar de pé até o fim da janela, logo
depois do fim). Nada sai antes, nem na queda de cada um. Por irmão que caiu: o prêmio de um chefão de evento, mais moedas
({_n(petreunion.COINS[0])} + {_n(petreunion.COINS[1])} × a sua parte), um item da tabela dele e:
- **O pó pelo seu grau:** o de um chamado do covil no grau do seu recorde da defesa, vezes {_n(petreunion.PO_K)} + a sua
  parte (no mínimo {_n(petreunion.PO[0])} + {_n(petreunion.PO[1])} × a sua parte).
- **A comida rara do irmão:** a do elemento dele (a Gosmatriz deixa uma qualquer), tanta quanto um chamado do covil come no
  mesmo grau.
- **O remédio:** quem estava lutando em alguma queda leva um remédio comum.
- **O ovo pela presença:** cada queda em que você estava lutando vale {_pct(petreunion.EGG_STEP)} de chance de um ovo
  raro ou melhor; estar nas três é ovo garantido. Ele vai para a chocadeira do rancho. Se a Rainha vier (com a oferenda), o ovo fica
  **esquentando**: não abre até ela cair ou ir embora.
- **Um lendário garantido por Reunião**, para uma conta só, sorteada entre quem estava lutando em alguma queda, com o
  peso das quedas que viu (quem viu as três tem o triplo da chance de quem viu uma). O sorteio é na hora do baú, e o
  lendário vem dentro dele, junto com o resto, mesmo com o baú cheio. Quem ganha recebe um aviso.
- **O relato:** quando o baú sai, o diário de cada um que lutou conta a Reunião inteira: a hora de cada queda, quem mais
  participou, quem mais caiu, quem mais fez combos e quem levou o lendário. No baú e no Diário, abra **Contribuição do grupo**
  para ver a parte de cada participante no prêmio e o porquê dela (quanto veio do dano, do que segurou e do que ajudou, na
  barra de três cores), a vida perdida após a defesa, a vida recuperada pelo próprio bichinho, os combos e as quedas. Os
  prêmios seguem a participação em cada irmão (veja **A participação**, na seção dos chefões) e a presença nas quedas.
- Se nenhum irmão cair, não há prêmio, ovo nem lendário.

### O prêmio da Rainha (a fase 2)
O baú da Reunião não muda: quem derrubou os três e perdeu a Rainha leva tudo o que está acima. A Rainha só paga se cair, numa
arca dela, no lugar:
- **Pela participação:** o pó e as moedas de um irmão (as mesmas contas de cima, pela sua parte nela) e
  {petlair.QUEEN_HELP} × a sua parte em fragmentos dela.
- **Pela presença na queda:** ela choca o ovo da noite. O seu ovo da Reunião, se ainda não foi aberto, passa a sair só do
  épico para cima (o lendário vai de {_pct(petreunion.egg_odds()['lendario'])} para
  {_pct(petreunion.egg_odds(petreunion.QUEEN_EGG_FROM)['lendario'])}): o mesmo ovo, nenhum a mais. E
  {petreunion.CRYSTALS} cristal de memória.
- **Um ovo lendário**, sorteado entre quem estava lutando na queda dela.
- **Quem ofereceu** leva também o prêmio da Rainha (veja Os chefões: o lendário, os fragmentos, os cristais, o pó, a pedra,
  o ovo lendário e a chance da relíquia lendária), numa arca à parte, e as doze relíquias vão com ela.
- Se ela for embora de pé, o ovo sai da chocadeira como veio, sem prêmio da Rainha."""


def _arena() -> str:
    label = {"abate": "o abate", "ajuda": "a ajuda", "time": "o abate de um aliado", "ultimo": "o último em pé"}
    pts = _and([f"{label.get(k, k)} {v}" for k, v in petarena.POINTS.items()])
    return f"""\
### Desafiar
Toque num bichinho e desafie: {pet.BATTLES_DAY} desafios por dia, até {pet.RIVAL_DAY} contra o mesmo. É um contra um,
sem sair do lugar (como o treino): a mesma luta de um ciclo da Arena, só com os dois. Quem cai volta em
{_n(pet.RESPAWN)} segundos, a areia fecha nos últimos {_n(petarena.CLOSE)} e vence o último em pé. Quem é desafiado nunca
perde nada. Doente demais (saúde abaixo de {pet.ROUND_MIN_HEALTH}), ele não luta.

### A Arena contínua
Quem está na Arena luta sozinho, um ciclo a cada {_h(pet.ROUND_EVERY)}: quem cai volta em {_n(pet.RESPAWN)} segundos, e
nos últimos {_n(petarena.CLOSE)} segundos a areia fecha; o último em pé leva o bônus. Os pontos do placar: {pts} (o
abate é o último golpe; quem soltou junto o combo que derrubou leva a ajuda). Um morador do rancho pode lutar pela conta
no lugar do seu (o ativo continua defendendo); um da reserva também vai, se houver vaga no rancho (ele passa a morar). Um
lutador por conta: trocar o ativo pelo que está na Arena põe o ativo no posto dele, e tirar do rancho tira da Arena.

**Ao vivo:** quem chega na Arena no meio de um ciclo de contas que se veem entra nele {_n(pet.ARENA_LEAD)} segundos
depois, e quem vai embora sai; o que já passou não muda. Com a areia quase fechando, ele espera o próximo. O placar, o
último em pé e o boletim saem quando o ciclo acaba.

### A liga
É diária, sem divisões. Os desafios dão pontos (vitória {petleague.WIN}, derrota {petleague.LOSS}), e a Arena também:
um a cada {pet.ARENA_HOUR} ciclos lutados e um a cada {pet.ARENA_PER_POINT} do placar (até {pet.ARENA_LEAGUE_MAX} da Arena
no dia cheio). Cada ponto paga {petleague.PER_POINT['coins']} moedas e {petleague.PER_POINT['po']} de pó, até
{petleague.CAP} pontos no dia, e cada ponto da Arena paga mais {pet.ARENA_PAY['coins']} moedas e
{_n(pet.ARENA_PAY['po'])} de pó. O dia cheio ({petleague.FULL} pontos) soma no contador da conta: uma pedra a cada
{petleague.STONE_EVERY} e um néctar a cada {petleague.NECTAR_EVERY}.

### O troféu
O 1º do dia entre quem lutou junto (com pelo menos {pet.ARENA_PRESENCE} ciclos) leva o troféu: no dia seguinte, a
defesa dele e a de quem defende junto anda mais depressa.

### A Noite da Arena
Todo sábado, das {petnoite.HOUR}h às {petnoite.HOUR + int(petnoite.STAY // 3600)}h (horário de Brasília), é a Noite da Arena: a mesma
Arena contínua, fora da hora do chefão de evento, com um prêmio no fim. Quem lutar pelo menos {petnoite.PRESENCE} dos
{int(petnoite.STAY // pet.ROUND_EVERY)} ciclos leva o baú da Noite, na Arena: {petreunion.COINS[0]} moedas mais até
{petreunion.COINS[1]} pela parte (os seus pontos sobre os do 1º da Noite), o pó de meio chamado do covil no grau do seu
recorde mais o da parte, e uma pedra de proteção. As moedas nunca ficam abaixo de {_n(petnoite.FLOOR)} vez o que a defesa
da conta daria nas duas horas (a média dos {petnoite.FLOOR_DAYS} dias antes): mesmo o último do placar sai ganhando de quem
ficou defendendo. Um item é sorteado entre quem levou o baú, com o peso dos ciclos lutados: ficar a Noite inteira dá mais
chance, seja qual for a força. Ele não é de lugar nenhum, então sai de um conjunto sorteado entre os
{len(petgear.SMITH_SETS)} que existem. Ele é lendário quando a Noite soma pelo menos {_n(petnoite.LEGEND_MIN)} pontos (todas as contas
juntas: uma Noite cheia passa, duas ou três contas sozinhas não); abaixo disso, sai com as chances de sempre. Dois dias
antes, o ponto da Arena no mapa ganha o selo da Noite com quanto falta, e o bloco da Noite, na Arena, diz quando começa; uma
hora antes, o aviso chega no sino.

**A escalação:** desde o selo (dois dias antes) e durante a Noite, escolha quem luta pela conta, no cartão da Arena (que
também mostra quantas contas já escalaram): o ativo ou um morador do rancho que não esteja numa expedição (um por conta;
escalar outro troca). Na hora, ele sai sozinho de onde estiver e vai
para a Arena, e a Noite vence tudo: dormindo, ele acorda; no chefão, no chamado ou no covil, sai da luta (o dano que já
deu continua contando). Durante a Noite ele fica preso lá: ninguém tira, nem pela troca de ativo, nem levando a outro
lugar, nem pondo para descansar. Só os escalados lutam: o morador que está no posto da Arena sem escala espera o fim. Entrar
na Arena durante a Noite é escalar, e o ativo que já estava na Arena quando ela começou é o escalado, se a conta não
escolheu outro. No fim, ele volta sozinho para onde estava (ou para o rancho, se o lugar não vale mais), e o morador
volta ao ofício. O morador escalado só vai numa expedição que volte antes do começo da Noite. Na Noite, o escalado luta
com a saúde cheia: entra nos ciclos mesmo doente, e a doença não tira força dele (a fome e a tristeza continuam pesando).
A saúde dele não muda por isso: ele volta com a que tinha, com o tempo que passou.

**O campeão da Noite** é o 1º do placar entre quem levou o baú, e a conta guarda quantas vezes venceu. Ele leva a
**Trombeta do Desafiante**, que só sai daqui: tocada num lugar de defesa (toque no lugar no mapa: com o bichinho lá, o
cartão mostra **Tocar a trombeta**; longe, leve ele antes; quando ela não pode tocar, o botão fica desativado e o
cartão diz o motivo e, se for o chefão de evento, a hora em que dá), chama na hora um chefão de evento para todos,
por {_n(petsessions.HORN_STAY / 60)} minutos, fora das horas do chefão da agenda (ou depois que ele caiu). Quem bate nele leva o prêmio de sempre do
chefão de evento; quem tocou leva também um item épico ou melhor, se ele cair com a conta batendo.

**O resultado da Noite:** depois que ela acaba, o cartão da Arena mostra a sua colocação e o botão **Ver o resultado** (na
primeira visita com o baú esperando, ele abre sozinho): o pódio, o seu prêmio (o que o baú tem, com o botão de abrir), o item
da Noite e para quem foi, a lista de quem lutou (pontos, ciclos e se levou o baú) e os destaques de quem causou mais dano,
quem levou mais (o tanque) e quem curou mais. Tocar num nome abre o painel dele: o prêmio que levou, de onde vieram os pontos (os abates, as
ajudas, o time e o último em pé, cada um com o quanto vale), e o somado dos ciclos (o dano por segundo de pé, de onde o dano
veio, o que levou, o que curou, os poderes, as quedas), com a reprise do melhor ciclo dele (com o 2×).
Os destaques não pagam nada a mais: o prêmio é o do placar."""


def _rancho() -> str:
    odds = _and([f"{petranch.RARITIES[r].lower()} {_pct(c)}" for r, c in petranch.ODDS.items()])
    trips = "\n".join(f"- **{t['label']}** ({t['hours']} h): {t['text']}" + (f" O guardião: {pet.TRIP_GUARD[k]['label']}." if k in pet.TRIP_GUARD else "")
                      for k, t in pet.TRIPS.items())
    return f"""\
A casa dele: lá ele descansa e sara mais depressa, sozinho.

### A máquina e os itens do rancho
A máquina sorteia um item do rancho por {_n(petranch.PRICE)} moedas ({odds}). A **cápsula** (dos chefões e das expedições)
é uma volta grátis. O item repetido sobe uma estrela. Os itens postos no rancho dão o efeito deles em casa: descanso,
comida, alegria, colheita, saúde.

### Os moradores
Até {petranch.RESIDENTS} bichinhos da reserva podem morar no rancho (o rancho com mais lugares abre mais, e o Leito de Ervas, prêmio do nível 10 do boticário, dá mais uma vaga). Cada um tem o **ofício** do
elemento e rende por dia; ele sobe de nível até {petranch.RES_GAP} abaixo do ativo e pode lutar na Arena pela conta.
Em casa ele **descansa**: a energia enche de 0 a 100 em {petranch.RES_REST:g} h, e os itens de descanso (a cama, a rede, a
nuvem) encurtam até {petranch.RES_REST_FAST:g} h. Quem vem do rancho para ser o ativo chega descansado, e isso permite o
rodízio de treino. Na expedição e na Arena ele não descansa.

### As expedições
Mande um morador viajar; o ativo continua defendendo. Um por destino, até três juntos.
{trips}

Para um morador de uma estrela sem efeito de personalidade, a chance de trazer uma comida rara é de
{_pct(pet.TRIPS['trilha']['rare'])} na Trilha, {_pct(pet.TRIPS['ruinas']['rare'])} nas Ruínas e
{_pct(pet.TRIPS['ilha']['rare'])} na Ilha. A Trilha também tem {_pct(pet.TRIPS['trilha']['remedy'])} de chance de
trazer um remédio comum, em um sorteio separado. Moradores sensíveis voltam mais cedo e têm menos chance de achá-lo.

O prêmio do começo cai antes do guardião, para todos; o do fim só vem para quem passa por ele. O guardião mede a
**força** do morador: o golpe e o poder por segundo, com os itens que ele veste, e o elemento conta
{_pct(pet.GUARD_EDGE[1] - 1)} a mais quando é forte contra o do guardião ({_pct(1 - pet.GUARD_EDGE[-1])} a menos quando é fraco).
Com a força do guardião, o morador passa numa sala; cada sala a mais aceita {str(pet.GUARD_K).replace('.0', '')} vezes menos força,
até {pet.GUARD_MAX}. Passa numa sala: {', '.join(f"{pet.TRIP_GUARD[k]['label']} com {pet.TRIP_GUARD[k]['hold']:,.0f}".replace(',', '.') for k in pet.TRIP_GUARD)}.
Para passar a tempo, na duração de base: {', '.join(f"{pet.TRIP_GUARD[k]['label']} com {math.ceil(pet.guard_need(k, pet.guard_most(k, pet.TRIPS[k]['hours']))):,}".replace(',', '.') for k in pet.TRIP_GUARD)}
(o curioso e o dorminhoco demoram mais e precisam de menos). O cartão do destino mostra as duas faixas e a força de cada
morador; a ficha de cada morador (o toque no nome dele) mostra a força dele contra cada guardião.

### A chocadeira
Os ovos ganhos (da Reunião, do covil, da Rainha e o selvagem das expedições) ficam guardados até você abri-los na
**chocadeira do rancho** (o painel Bichinhos). A raridade já está decidida no ovo: abrir depois não muda. O bichinho
nasce na reserva. O que já se sabe aparece antes de abrir, no baú e na chocadeira: o ovo da Rainha é sempre lendário (a
casca de ouro) e o selvagem, sempre comum; o da Reunião e o do covil são de sorteio, e mostram o piso ("raro ou melhor") e
a chance de sair lendário. Esses só contam a raridade quando a casca racha. O ovo da Reunião com a Rainha a caminho fica esquentando: abre quando ela
cair ou for embora."""


def _ovos() -> str:
    dex = "; ".join(f"{n} espécies, {text}" for n, _, _, text in petdex.MILESTONES)
    return f"""\
### Nascer
Cada pipeline de abertura ou de cadastro choca um ovo uma vez. O cardline escolhe as cartas, e as que ficam de fora
puxam a sorte: uma pipeline grande dá mais chance de raro, épico e lendário. A chance de nascer **brilhante** é de 1 em
{round(1 / pet.SHINY_RATE)} (o dobro com carta rara na pipeline). Com um ativo, o novo vai para a reserva.

### A reserva
Cabem {pet.RESERVE}, e o tempo não passa para eles: na reserva, a energia também não volta (no rancho, como morador, volta).
As moedas e as comidas são da conta e andam com o ativo.

**Ver sem trocar:** toque num morador ou num da reserva para abrir a ficha dele, só para ler: a energia, o nível e o XP,
as forças, o equipamento e os talentos. Subir de fase, despertar a forma e aprender talentos esperam ele virar o ativo.

### A troca do ativo
**Trocar** põe um da reserva ou do rancho como o ativo, e o ativo fica no lugar dele: na reserva, na vaga do rancho (com o
ofício do elemento dele) ou na Arena, lutando pela conta. Quem está numa expedição troca quando voltar.
- A primeira troca de cada bichinho no dia é **grátis**. Depois, cada uma custa {_n(pet.SWAP_BASE)} moedas, e o preço
  dobra a cada troca do mesmo bichinho ({_n(pet.SWAP_BASE)}, {_n(2 * pet.SWAP_BASE)}, {_n(4 * pet.SWAP_BASE)}…). À
  meia-noite, volta a ser grátis. Pôr para morar, tirar, mandar para a Arena e ler a ficha não custam nada.
- **As cotas do dia são da conta:** os energéticos e os remédios do boticário, as compras com limite da feira e os
  objetivos do dia e da semana passam para quem entra. Trocar não as renova.

### A vida e a despedida
Ele vive de {pet.SPAN_DAYS[0]} a {pet.SPAN_DAYS[1]} dias (mais com a raridade e o néctar). Vai embora de velhice, de doença
(fome ou tristeza) ou pela despedida, que você escolhe. Quem se vai fica no **salão** e deixa a herança:
- **Os cristais de memória**, pela raridade e pelo nível, e {petgoals.LIFE_CRYSTALS} por marco da vida cumprido.
- **A linhagem:** {_pct(petlegacy.LINEAGE_K)} nas forças por ponto, até {petlegacy.LINEAGE_MAX}.
- **A volta rápida:** o próximo ganha o dobro de experiência até {_pct(petlegacy.CATCHUP)} do nível do último
  ({_pct(petlegacy.CATCHUP_FULL)} se ele cumpriu todos os marcos da vida).
- **A lembrança:** um talento dele, para o próximo nascer sabendo.

Quem sai da reserva pela despedida deixa só cristais (do raro para cima, já no nível 1).

### A fusão
Dois do salão viram um ovo, com fragmentos de chefões ({petlegacy.FUSE_K} por estrela dos dois). O filho começa com parte
das forças de cada um e pode subir de raridade.

### O Monstrodex
Cada espécie criada e cada forma despertada entra no Monstrodex (Mais → Álbum). Os marcos: {dex}."""


def _objetivos() -> str:
    daily = _and([petgoals.DAILY[k][0].format(n=petgoals.DAILY[k][1]) for k in petgoals.current(petgoals.DAILY)])  # sem os que saíram (a pipeline)
    weekly = _and([petgoals.WEEKLY[k][0].format(n=petgoals.WEEKLY[k][1]) for k in petgoals.current(petgoals.WEEKLY)])
    life = _and(list(petgoals.LIFE.values()))
    return f"""\
### Os objetivos
- **Do dia** ({petgoals.PICK} sorteados entre: {daily}): {petgoals.DAY_COINS} moedas e {petgoals.DAY_XP} de experiência cada,
  e {_n(petgoals.DAY_BONUS)} a mais pelos três.
- **Da semana** ({petgoals.PICK} sorteados entre: {weekly}): {petgoals.WEEK_PO} de pó cada, e uma pedra pelos três.
- **Da vida:** {life}. Cada um vale {petgoals.LIFE_CRYSTALS} cristais na despedida.
- **A vitória na arena** do dia e da semana conta o desafio vencido e o ciclo da Arena em que ele foi o último em pé (o
  morador do rancho conta para a conta).
- **Os chefões** contam quando o prêmio sai, caindo ou não: o de evento, o chamado do covil (quem chamou e quem ajudou), a
  Rainha e a Reunião dos Filhos (que conta como um chefão e também no objetivo da Reunião).
- **A forja** conta cada tentativa do refino, dando certo ou não. **As compras** contam na barraca que vende: a quitanda
  (as comidas, as raras e o bolo), o boticário (os remédios, os energéticos e os elixires) e o ferreiro (o estoque do dia,
  a encomenda, a aposta, a pedra e os berrantes). O ateliê não tem objetivo.
- **A pipeline** não conta mais nos objetivos desde {petgoals.ITEMS_FROM[8:]}/{petgoals.ITEMS_FROM[5:7]}: ela segue dando comida, moedas e itens ao bichinho.

### O relógio do jogo
- A defesa: uma rodada a cada {_h(petdefense.LEVEL_TIME)}, até {_h(petdefense.CAP)} sem ninguém olhar.
- A Arena: um ciclo a cada {_h(pet.ROUND_EVERY)}.
- O clima: muda a cada {_h(pet.WEATHER_STEP)}.
- O chefão de evento: a cada {_h(petdefense.BOSS_EVERY)}.
- A Reunião dos Filhos: toda terça, das {petreunion.HOUR}h às {petreunion.HOUR + int(petreunion.STAY // 3600)}h, e, com a oferenda das doze relíquias, a Rainha das Doze {_h(petreunion.PREP)} depois da queda do último filho.
- O dia vira à meia-noite (horário de Brasília): os limites, a liga, os objetivos e o estoque do ferreiro.
- A semana: a mecânica dos chefões, o prêmio grande do covil e a pedra do ferreiro.

Olhar não faz o jogo andar mais depressa: o tempo conta sozinho, e a página faz a conta quando você volta."""


def _amigos() -> str:
    bonds = _and([f"{label} ({n} combos)" for n, label in pet.BONDS])
    return f"""\
Nos lugares aparecem os bichinhos das contas que você pode ver (até {pet.NEIGHBORS} por cena). Toque num deles para:
- **Fazer carinho** (torcer): um por dia em cada um.
- **Brincar junto:** no mesmo lugar, uma vez por dia em cada par.
- **Dar um presente:** uma comida da sua sacola, que ele come na hora com todos os efeitos, mesmo dormindo: com o guaraná ou o açaí ele acorda e fica acordado; com as outras comidas, come e volta a dormir. Um presente por dia em cada um. A comida segue os limites normais de alimentação. O cristal de memória não vai de presente.
- **Desafiar:** veja *A Arena e a liga*.

### Os laços
Defender e lutar junto fazem combos, e os combos fazem os laços: {bonds}. Cada nível de laço deixa o combo dos dois
{_pct(pet.BOND_K)} mais forte, e o amigo de laço Parceiros ou mais pode ser chamado com o Berrante.

### Defender junto
Os amigos no mesmo lugar entram no seu time da defesa, e você no deles. É o que mais faz a defesa render no começo:
um bichinho forte no lugar leva o time a níveis que o seu não passaria sozinho.

### A caixa de sugestões
No rancho, mande ideias para o jogo e vote nas dos outros. A equipe responde com a decisão."""


def _recursos() -> str:
    return "\n".join(f"- **{label}.** Vem de: {src} Serve para: {use}" for _, label, src, use in pet.RESOURCES) + f"""

As moedas e a sacola são da conta e andam com o ativo. O pó, a pedra, o cristal, o néctar, os
fragmentos e as barracas da feira são da conta: ficam para os próximos."""


def _automacao() -> str:
    return """\
Dá para jogar por um programa, pelas mesmas regras da página: o servidor decide o resultado, o programa só escolhe a
ação.

- Crie um token no **Perfil → Tokens de acesso**, escopo *Bichinho*, e mande `Authorization: Bearer cl_…`.
- O contrato (as rotas, o que cada uma faz e o formato de cada ação) está em `GET /api/pet/openapi`.
- Este manual está em `GET /api/pet/manual` (JSON, por seção) e `GET /api/pet/manual?formato=md` (o texto inteiro).
- A caixa de sugestões do rancho também: `GET /api/ideas` lê e `POST /api/ideas` manda (votar e decidir, só na página).
- Releia os dois quando o `version` mudar.
- O que o programa faz aparece no diário marcado como feito pelo token."""


SECTIONS: list[dict] = [
    {"key": "comeco", "title": "O começo", "summary": "O primeiro dia, o elemento e as três builds.", "body": _comeco,
     "api": "Sem monstrinho: `POST /api/pet` com `name`. A afinidade está em `pet.affinity`; a comida em `pet.items`.",
     "sources": ("pet", "petgoals")},
    {"key": "barras", "title": "As barras e os cuidados", "summary": "Comida, alegria, energia, saúde e a personalidade.",
     "body": _barras, "api": "`/api/pet/act`: `comer` (a chave da comida), `carinho` (`cafune`, `elogio`, `cocegas`, `abraco`), "
     "`bronca` (`olhar`, `voz`, `castigo`), `brincar` (a chave da brincadeira), `descansar`, `acordar`. As barras em `pet.needs`, "
     "a faixa da saúde em `pet.health_band`. O comportamento (o mapa, a sonda e as decisões de luta) em `GET /api/pet/comportamento`.",
     "sources": ("pet", "petbrain", "petbehavior", "petidentity", "petbirth", "petmoments", "petlean", "petbond", "petmind", "petsignature")},
    {"key": "elemento", "title": "O elemento", "summary": "A roda, a natureza, o segundo elemento e o clima.", "body": _elemento,
     "api": "`/api/pet/act` `avesso` bebe o Elixir guardado; `elixir` compra (com ele na feira; `arg` `molde` ou `esquecimento` compra os outros dois).", "sources": ("pet", "petshop")},
    {"key": "treino", "title": "Treinar", "summary": "O mini jogo, a teima, o Campo e o treinador.", "body": _treino,
     "api": "`POST /api/pet/train` com `stat` e `solo`; sem `solo`, termine em `/api/pet/train/finish` com o `token` e a nota. "
     "O Elixir do molde: `/api/pet/act` `molde` com as partes (`forca:3,vida:1`; a prévia em `pet.molde`), e `elixir` com `molde` compra. "
     "O treinador: `POST /api/pet/spar` com `mode` `ataque` ou `defesa`.", "sources": ("pet", "petarena")},
    {"key": "crescer", "title": "Níveis, fases e talentos", "summary": "As fases, a árvore, os nós de atributo e as escolhas únicas.",
     "body": _crescer, "api": "`/api/pet/act`: `talento` com `chave:grau` (o grau que vai aprender; no V com duas versões, "
     "`chave:5:versao`), `atributo_talento` com `chave:etapa:atributo` (etapa 1 a 4; o atributo do ramo, ex.: "
     "`brilho:1:inteligencia`), `caminho` com a chave da escolha única, `refazer` (bebe o Elixir do esquecimento; o `arg` não conta), `lembranca`, "
     "`habilidade` com a chave da habilidade (`pet.talents.ability.options`). "
     "A árvore em `pet.talents`; o valor de verdade de cada talento em `GET /api/pet/talentos/valor`.",
     "sources": ("pet", "pettalents", "petpower", "petsupport", "petlegacy", "petskills")},
    {"key": "lugares", "title": "Os lugares e a defesa", "summary": "O mapa, a fronteira, a defesa que anda sozinha e os conjuntos.",
     "body": _lugares, "api": "`/api/pet/act` `ir` com a chave do lugar (`pet.places[].key`). A defesa em `GET /api/pet/defense`; "
     "os postos em `POST /api/pet/defense/post`; os baús em `POST /api/pet/chests/open` com `place`. O boletim: as linhas do "
     "`diary` com `kind` `report`. Chat: `GET /api/pet-chat` lê (pelo token, as últimas 30 e sem os retratos; guarde o "
     "`last_id` e mande em `after` para receber só as novas; `to_me` marca quem mencionou um bichinho seu), `POST /api/pet-chat` envia com `text` e devolve o ID, "
     "`GET /api/pet-chat/mentions?q=…` sugere a chave para pôr no texto, `DELETE /api/pet-chat/{message_id}` apaga uma "
     "mensagem sua. Para compartilhar uma peça, procure com `q=%25` e o nome, e envie a `tag` da sugestão. "
     "A ficha atual fica em `GET /api/pet-chat/{message_id}/items/{item_id}`. "
     "As notas de publicação estão em `GET /api/pet/changelog`.",
     "sources": ("pet", "petdefense", "petgear", "petchest", "petreport", "petchat")},
    {"key": "equipamento", "title": "O equipamento", "summary": "Os seis tipos, a qualidade do lendário, a forja, o elevar, o cubo, a assimilação, as relíquias e o baú.",
     "body": _equipamento, "api": "`GET /api/pet/gear`. `/api/pet/act`: `vestir`/`tirar` (o id; `ID@MORADOR` no morador), "
     "`forjar` (`ID`, `ID:pedra`, `ID:volta` do +10 em diante, ou `ID:pedra:volta`), `elevar`, `cubo`, `assimilar` (`RECEPTOR:DOADOR:ATRIBUTO`), `efeito`, `trocar_pedra` (`ID` ou `ID:proteger`), `estrela`, `desmontar` (`ID` ou `ID,ID,ID`), "
     "`salvar_equipamento`, `usar_equipamento`, `apagar_equipamento`.", "sources": ("petgear", "petunique", "petlegacy", "petshop")},
    {"key": "feira", "title": "A feira", "summary": "As quatro barracas, o que cada nível abre e o ferreiro.", "body": _feira,
     "api": "`GET /api/pet/feira`. Com ele na feira: `comprar`, `vender`, `ferreiro` (o id do estoque), `investir` (a barraca), "
     "`encomenda` (`tipo:gema`), `aposta`, `pedra_ferreiro`, `bau` (o tamanho), `berrante`, `berrante_reforco`, `berrante_comando`, `elixir`, `estilo`.",
     "sources": ("petshop", "pet", "petlook")},
    {"key": "chefoes", "title": "Os chefões", "summary": "O de evento, o Berrante, o covil e a Rainha das Doze.", "body": _chefoes,
     "api": "O de agora em `pet.event`. O covil: `GET /api/pet/lair` e `POST /api/pet/lair` com `place` e `tier`. A Rainha vem só pela "
     "oferenda na Reunião (`POST /api/pet/reuniao/oferenda`). O Berrante: `GET /api/pet/chamado` (a prévia) e `POST /api/pet/chamado` com o `ver` dela; "
     "`defense=true` na prévia e `defense: true` no corpo chamam reforço para o muro. `voltar_chamado` sai e `dispensar_reforcos` manda os reforços de volta.", "sources": ("petdefense", "petlair", "petcall", "petgear")},
    {"key": "reuniao", "title": "A Reunião dos Filhos", "summary": "Toda terça à noite: três chefões juntos, o foco e o ovo.",
     "body": _reuniao, "api": "`POST /api/pet/reuniao/foco` escolhe o alvo da conta. `POST /api/pet/reuniao/comando` escolhe o alvo de todos. Ambos recebem `focus` com `auto`, `escudo`, `cura` ou `golpe`. "
     "`POST /api/pet/reuniao/oferenda` (sem corpo) oferece as doze relíquias; `reunion.offering` diz quem ofereceu e `reunion.offer` se a sua conta pode.",
     "sources": ("petreunion", "petchest")},
    {"key": "hora", "title": "A Hora dos Chefes", "summary": "Todo domingo à noite: todos os chefões de evento ao mesmo tempo, a rota e o baú.",
     "body": _hora, "api": "A Hora em `GET /api/pet/eventos` (`hora`: quando, os chefões e os lugares, a vida de cada um na de agora, "
     "`mine` com as quedas e a parte da conta, e a rota do ativo em `route`). `/api/pet/act`: `rota_hora` com os lugares na ordem, "
     "separados por vírgula (`vulcao,pico,praca`), e `sem_rota_hora` tira a rota.", "sources": ("pethora", "petdefense", "petchest")},
    {"key": "arena", "title": "A Arena e a liga", "summary": "Os desafios, a Arena contínua, a liga do dia e o troféu.",
     "body": _arena, "api": "`POST /api/pet/{id}/battle` desafia; `ir` `arena` luta os ciclos; `arena_morador` (`ir:ID`, "
     "`voltar:ID`) põe um morador; `escalar` (o id) e `desescalar` cuidam da Noite (a escala em `arena_board.night.lineup`). A liga em "
     "`GET /api/pet/ranch`.", "sources": ("pet", "petarena", "petleague", "petnoite")},
    {"key": "rancho", "title": "O rancho e as expedições", "summary": "A máquina, os moradores, as viagens e a chocadeira.",
     "body": _rancho, "api": "`/api/pet/act`: `rancho` (`capsula`, `girar` ou a arrumação de um item), `morador` (`por:ID`, "
     "`tirar:ID`), `expedicao` (`destino:ID`, ex.: `trilha:12`). Os ovos em `eggs` (a tela); abra com `POST /api/pet/eggs/open` "
     "(`egg_id`, `name`).", "sources": ("petranch", "pet")},
    {"key": "ovos", "title": "Ovos, reserva e despedida", "summary": "Nascer, a reserva, a herança, a fusão e o Monstrodex.",
     "body": _ovos, "api": "`GET /api/pet/{id}` lê a ficha de um seu fora do ativo (`mine: true`), sem trocar. "
     "`POST /api/pet/swap` com `{pet_id, cost}`: `cost` é o `swap_cost` lido (em `reserve[]`, `pet.residents.list[]` ou na ficha); "
     "preço diferente responde 409 com o preço novo. `POST /api/pet` com `run_id`; `/release`, `/retire`, `/fuse`; "
     "`POST /api/pet/eggs/name`.", "sources": ("pet", "petlegacy", "petdex")},
    {"key": "objetivos", "title": "Os objetivos e o relógio", "summary": "Os objetivos do dia, da semana e da vida, e o ritmo do jogo.",
     "body": _objetivos, "api": "Os objetivos em `pet.goals`.", "sources": ("petgoals", "petdefense", "pet")},
    {"key": "amigos", "title": "Os outros bichinhos", "summary": "Carinho, brincar, presentes, laços e defender junto.",
     "body": _amigos, "api": "`POST /api/pet/{id}/cheer`, `/play`, `/gift` (`item`), `/battle`. Quem está onde: "
     "`GET /api/pet/ranch` e `pet.scene.others`.", "sources": ("pet", "petcall")},
    {"key": "recursos", "title": "Os recursos", "summary": "De onde vem e para que serve cada coisa que a conta guarda.",
     "body": _recursos, "api": "As moedas em `pet.coins`; o resto em `GET /api/pet/gear`.", "sources": ("pet",)},
    {"key": "automacao", "title": "Jogar por um programa", "summary": "O token de acesso, o contrato e este manual.",
     "body": _automacao, "api": "", "sources": ("petopenapi", "auth")},
]


# --- a saída ---------------------------------------------------------------------------------------

def _inline(text: str) -> str:
    text = html.escape(text, quote=False)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", text)
    return re.sub(r"(?<![\w*])\*([^*]+)\*(?![\w*])", r"<i>\1</i>", text)


def to_html(md: str) -> str:
    """O Markdown curto das seções em HTML: parágrafos, listas, subtítulos, negrito, itálico e código. Tudo escapado."""
    out, para, items = [], [], []

    def flush() -> None:
        if para:
            out.append(f"<p>{_inline(' '.join(para))}</p>")
            para.clear()
        if items:
            out.append("<ul>" + "".join(f"<li>{_inline(i)}</li>" for i in items) + "</ul>")
            items.clear()

    for line in md.splitlines():
        s = line.strip()
        if not s:
            flush()
        elif s.startswith("### "):
            flush()
            out.append(f"<h4>{_inline(s[4:])}</h4>")
        elif s.startswith("- "):
            if para:
                flush()
            items.append(s[2:])
        elif items and line.startswith("  "):
            items[-1] += " " + s  # a continuação do item
        else:
            if items:
                flush()
            para.append(s)
    flush()
    return "".join(out)


def sections() -> list[dict]:
    """As seções prontas: o texto em Markdown e em HTML, e o que um programa precisa saber."""
    out = []
    for s in SECTIONS:
        md = s["body"]().strip()
        out.append({"key": s["key"], "title": s["title"], "summary": s["summary"], "md": md, "html": to_html(md), "api": s["api"]})
    return out


INTRO = ("O manual do Bichinho do cardline: as regras do jogo, por seção. Os números são os de agora, tirados do próprio "
         "jogo.")


def data() -> dict:
    return {"version": VERSION, "intro": INTRO, "sections": sections()}


def markdown() -> str:
    """O manual inteiro em Markdown, para quem lê por programa (e a cópia do git, `docs/manual-bichinho.md`)."""
    parts = [f"# O manual do Bichinho\n\nVersão {VERSION}. {INTRO}\n"]
    for s in sections():
        parts.append(f"## {s['title']}\n\n_{s['summary']}_\n\n{s['md']}\n")
        if s["api"]:
            parts.append(f"**Pelo token:** {s['api']}\n")
    return "\n".join(parts)
