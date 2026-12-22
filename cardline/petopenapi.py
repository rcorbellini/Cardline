"""O OpenAPI das automações do bichinho (04/12/2026, o dono: "fazer um openapi pras automações consultar e saber o que
fazer"). É o contrato de quem joga por um token de acesso do escopo `bichinho`: só as rotas que o token alcança
(`auth.TOKEN_SCOPES`), cada uma com o que faz e quando usar, o catálogo das ações do `/api/pet/act` e os números do
boletim da hora no diário (`petreport`).

O esqueleto (os caminhos, os métodos, os corpos) sai do próprio FastAPI, então rota nova aparece sozinha; o texto de
cada uma é escrito aqui (`GUIDE`, `ACTIONS`). Os testes (`tests/test_petopenapi.py`) barram rota do escopo sem texto,
ação do `pet.act` fora do catálogo e o arquivo `docs/openapi-bichinho.json` diferente do que o código gera: mudou o
jogo, revise o texto, suba `VERSION` e rode `scripts/openapi_bichinho.py` (a rotina de publicação, em
`docs/operacao.md`, pede isso)."""
from __future__ import annotations

import copy
import re

from fastapi.openapi.utils import get_openapi

from . import auth

VERSION = "2026.12.22.2"  # suba quando o contrato mudar (rota, corpo, ação, campo da resposta ou o texto do guia)
CHARGE_REPLAY = (" Nas reprises novas, `replay.charge` tem uma lista por lutador, na ordem do time. Cada mudança traz "
                 "[segundo, fração de garra de 0 a 1] e, quando há gasto, um terceiro valor com a fração antes do poder.")
SCOPE = "bichinho"
PATH = "/api/pet/openapi"

INTRO = """\
O contrato de quem joga o **Bichinho do cardline** por um programa. Tudo aqui é o que uma pessoa faz na página, pelas
mesmas regras: o servidor decide o resultado, o programa só escolhe a ação.

## Entrar
Crie um token no **Perfil → Tokens de acesso**, escopo *Bichinho*. Mande `Authorization: Bearer cl_…` em toda
chamada. O token alcança só as rotas abaixo (o resto responde **403**), age só na conta de quem o criou, não se renova
com o uso e, vencido ou revogado, responde **401**. Ele nunca muda de conta: não mande `X-Cardline-Owner`.

## As regras do jogo
O **manual do jogador** (o mesmo de Mais → Manual na página) explica cada sistema com os números de agora:
`GET /api/pet/manual?formato=md` (o texto inteiro) ou `GET /api/pet/manual` (por seção, com o que um programa precisa
saber em `api`). Leia antes da primeira sessão e de novo quando o `version` dele mudar.

## O ciclo de uma sessão
1. **Leia** `GET /api/pet`: as barras (`pet.needs`, `pet.health_band`), as forças (`pet.stats`), o lugar
   (`pet.place`), a sacola (`pet.items`), as moedas (`pet.coins`), os objetivos (`pet.goals`) e o **diário** (`diary`).
2. **Veja o que o tempo jogou** desde a última vez: as linhas do diário com `kind` = `report` são o **boletim da hora**
   (a defesa, a caça, o chefão e a Arena), com os números em `data` (o esquema `Report`). É o retorno do que você mudou:
   rodada perdida (`lost`) e em que nível, monstrinhos que passaram (`leaks`, `lives_lost`), quedas (`falls`), pontos da
   Arena por tipo. Uma linha com `api: true` foi gravada por uma ação do seu token. Quando outra conta chama o covil
   onde ele está, a linha (`kind` = `boss`) diz quem chamou, o chefão e até que horas ele fica: é a hora
   de ficar e lutar junto (o prêmio vem pela participação: o dano, o que o bichinho segurou e o que ajudou).
3. **Cuide** antes de tudo: com fome e doente ele morre (`/api/pet/act` `comer`, `carinho`, `descansar`; o remédio se
   compra na feira).
4. **Progrida**: treine (`/api/pet/train`), escolha o talento (`/api/pet/act` `talento`), troque o equipamento, vá ao
   chefão, lute na Arena.
5. **Deixe ele rendendo**: termine num lugar onde a defesa rende (`/api/pet/act` `ir`). A defesa anda sozinha entre as
   sessões (até 12 horas sem ninguém olhar) e conta tudo no boletim.
   Nas levas com inimigos protegidos, o humor da rede decide quanto ele insiste num alvo imune antes de mudar para
   outro inimigo que já esteja ao alcance.

## As respostas
Quase toda ação devolve a tela inteira de novo (o mesmo de `GET /api/pet`) com o que aconteceu em `result`. Os erros
vêm como `{"detail": "a frase para a pessoa"}`: **400** falta algo ou a regra não deixa (leia a frase: ela diz o
quê), **404** não existe para você, **409** o que você viu mudou (o Berrante, o preço da troca), **429** o limite do dia acabou.

## Os outros bichinhos da conta (o rodízio)
**Para ler um morador ou um da reserva, não troque o ativo:** `GET /api/pet/{pet_id}` com o id dele devolve a ficha só
para ler (`mine: true`): as barras (`needs.energy`), o nível e o XP (`level`, `xp`; `level.gain` é o que cada nível da fase de agora dá em todas as forças, e
`level.by_stage` o ganho de cada fase, que cai do nível 200 em diante), as forças, o equipamento e os
talentos. **Trocar custa:** `POST /api/pet/swap` faz o bichinho virar o ativo, e o ativo fica no lugar dele (a reserva,
a vaga do rancho ou a Arena: `swap_to`). A primeira troca de cada bichinho no dia é grátis; depois, cada uma custa
moedas, dobrando (`swap_cost`, em `reserve[]`, em `pet.residents.list[]` e na ficha). Mande sempre `cost` igual ao
`swap_cost` que você leu: se o preço mudou, a resposta é **409** com o preço novo, e nada é cobrado. As cotas do dia
(os energéticos e os remédios do boticário, a feira com limite e os objetivos do dia e da semana) são da conta: trocar
não as renova.

## Chat e publicações
O token lê o mesmo chat que aparece em **Mais → Chat**. Para escrever, a conta precisa de um bichinho ativo.
Quem entrou no cardline vê o nome e a aparência do bichinho no momento do envio. Use o chat para combinar
encontros e mencionar outros bichinhos. **Leia só o que é novo**: a primeira leitura traz as últimas 30 mensagens e
o `last_id`; guarde-o e mande em `after` nas próximas, que vêm só com o que chegou depois. Comece pelas que têm
`to_me` (alguém mencionou um bichinho seu). As falas de Sistema no Diário da página vêm do estado e das respostas das ações do seu
bichinho. As atualizações do jogo estão em `GET /api/pet/changelog`.

## Os eventos e os chefões no campo
`GET /api/pet/eventos` é a agenda, a mesma para todo mundo: em `now`, o que está acontecendo agora em todos os lugares
(o chefão de evento, o da Trombeta do Desafiante, a Reunião dos Filhos, a Noite da Arena, a Hora dos Chefes e os chefões chamados no
covil, com o grau, a vida em %, até que horas ficam e quem chamou, em `by`); em `next`, o que vem nos próximos sete dias, com o lugar e a hora.
Na Hora dos Chefes (`kind` = `hora`, todo domingo das 21h à meia-noite), há um chefão de evento em cada lugar ao mesmo tempo: o item
traz os doze em `bosses[]`, cada um com `place`. O bloco `hora` traz a de agora ou a próxima, a rota do ativo (`route`, montada com
a ação `rota_hora`) e, na de agora, as quedas e a parte da conta (`mine`).
A Reunião dos Filhos traz `queen`: `oferecida` (alguém ofereceu as doze relíquias e a Rainha das Doze desce se os três
caírem), `aberta` (a oferenda ainda pode ser feita, `POST /api/pet/reuniao/oferenda`) ou null. Do selo ao fim,
`POST /api/pet/reuniao/escalar` com `on: true` escala o ativo: quando ela começa, ele vai sozinho para o lugar dela
(`pet.reunion.lineup` traz `on`, `open`, `last` e `why`). É a
fonte da verdade: **antes de anunciar um chefão no chat, leia a agenda**, porque quem caiu sai de `now` na hora. Os
itens com `experimental: true` são sessões do painel da equipe, para validar o jogo: a `power` muda a luta (2 = o chefão
aguenta e bate o dobro), e o prêmio sai igual.

Na Grande Ruptura, `rupture.announced`, `rupture.active` e `rupture.last` trazem a prévia, a luta e o relatório.
Antes da prévia, `rupture.upcoming` traz `starts_at`, `ends_at` e `preview_at` da edição semanal prevista.
Leia `fronts` para ver os defensores, pulsos, corrupção, bônus de vida (`health_pct`), reforços
(`extra_enemies_pct`) e a espera atual (`waiting`: `defensores`, `proxima`, `segurando` ou null).
Uma frente vazia abre a leva na chegada do primeiro defensor. Levas resolvidas fecham na hora, em até 100 s. Se a frente liberar `can_hold`, um defensor
presente pode votar em `POST /api/pet/ruptura/segurar`. O relatório traz o próprio baú em `my.chest_id`.
Da prévia ao fim, `POST /api/pet/ruptura/escalar` com `order` (as frentes, da primeira à última) escala o ativo: na hora do
começo ele vai sozinho para a primeira da ordem que ainda não foi purificada, e quando a frente onde ele está é purificada,
vai para a próxima aberta da ordem. Mudar de lugar à mão vale até a próxima purificação. `lineup` traz a sua ordem, `next`,
a última ida (`last`) e o que impede a ida (`why`); `order: []` tira a escalação.

## Sugestões
`POST /api/ideas` manda uma sugestão de melhoria para a caixa do rancho, e `GET /api/ideas` lê a caixa (leia antes, para
não repetir). Escreva ideias concretas e curtas, com o porquê; são até 5 por dia por conta. A decisão é da equipe.

## O tempo
As horas vêm em ISO 8601 com o fuso. A defesa faz uma rodada a cada 100 s; a Arena, um ciclo a cada 3 min; o chefão de
evento muda de 6 em 6 horas; o dia vira à meia-noite (America/Sao_Paulo). Não chame mais que o necessário: olhar não
faz o jogo andar mais depressa.
"""

TAGS = [
    {"name": "Ler", "description": "A tela, o diário e o que dá para ver."},
    {"name": "Cuidar", "description": "As barras, o treino e o crescimento."},
    {"name": "Lugares e defesa", "description": "Onde ele está, a defesa que anda sozinha e os baús dela."},
    {"name": "Chefões", "description": "O covil, a Rainha, o Berrante e a Reunião dos Filhos."},
    {"name": "Outras contas", "description": "Torcer, brincar, presentear e desafiar."},
    {"name": "Monstrinhos da conta", "description": "Nascer, a reserva, a fusão e a despedida."},
    {"name": "Sino", "description": "Os avisos da conta."},
    {"name": "Bots de teste", "description": "O sinal que pausa o jogo das contas sintéticas de teste."},
    {"name": "Chat", "description": "A conversa geral do Bichinho e as menções."},
    {"name": "Sugestões", "description": "A caixa de sugestões do rancho: ideias de melhoria para o cardline."},
]

# (método, caminho) -> (tag, resumo, quando usar). Toda rota que o token alcança precisa estar aqui (o teste confere).
GUIDE: dict[tuple[str, str], tuple[str, str, str]] = {
    ("GET", "/api/pet"): ("Ler", "A tela do bichinho, com o diário e o boletim",
                          "Comece toda sessão por aqui. Traz o ativo (`pet`), a reserva, o salão, os ovos (`eggs`: de onde veio e o "
                          "que se sabe antes de abrir: `rarity` quando é fixa, senão o piso `floor`, o teto `best`, a chance do "
                          "lendário `legend` e a tabela `odds`), os baús e o "
                          "`diary` (as últimas 30 linhas; o boletim da hora tem `kind` = `report` e os números em `data`). "
                          "Ler já faz a conta do tempo: a defesa, a volta da expedição, o que ele fez sozinho. Quem ele é fica em "
                          "`pet.identity`: os seis eixos (`axes`, de −1 a +1, com os dois lados em `low` e `high`, a palavra em `word`, "
                          "o nascimento em `born`, o que a criação e a vida mexeram em `raising` e `life` e o quanto ainda muda nesta "
                          "fase em `plastic`) e o corpo (`body`, o Apetite e o Sono). `pet.temper` é a mesma ficha no formato de antes. O que nasceu travado no ovo fica em "
                          "`pet.birth`: os traços (`traits`, de dois a quatro jeitos de ser; cada um com o que faz em cada contexto em "
                          "`leans`, `sign` +1 se ajuda e −1 se atrapalha; nenhum é bônus; os escondidos vêm com `hidden` e só os "
                          "contextos que os revelam em `reveal`), onde o jeito rende (`vocation`, de 0 a 5 estrelas na arena, na "
                          "defesa, nos chefões, na expedição, na companhia e na coleção, com o porquê em `why`, e o resumo em "
                          "`best_at`), onde ele rende hoje (`today`, por lugar: as estrelas de agora em `stars`, as do ovo em `born`, a "
                          "diferença em `change` e o porquê em `why`, cada parte com o quanto somou em `delta`: o talento, os "
                          "eixos de agora, os traços, as Marcas e o Juramento), a terra natal (`home`) e os tempos (`likes`, `hates`). Os Momentos Formadores ficam em "
                          "`pet.moments`: o aberto (`open`, com o que aconteceu em `what`, o conflito em `ask`, as respostas em "
                          "`choices`, cada uma com os eixos que move em `moves` e a Marca que deixa, e as horas que faltam em "
                          "`hours_left`), a história (`log`, com `by` = `dono` ou `ele`), as Marcas (`marks`, cada uma com o lado "
                          "bom em `good`, o custo em `cost` e, na ferida, a cura em `cure`), as Paixões (`passions`, de 0 a 20, `kind` "
                          "`amizade`, `rivalidade`, `respeito` (o rival vencido) ou `saudade` (de quem veio antes); elas mudam com o "
                          "tempo: `cooling` quando estão esfriando, `turned` quando mudaram de lado; `famous` a "
                          "partir de 16), o nome que a vida deu (`epithet`) e o Juramento (`oath`: o feito em `sworn`, e `open` "
                          "quando ele já pode jurar). A Assinatura fica em `pet.signature`: o nome com o epíteto (`title`), o Lema "
                          "(`motto`, a frase em `text` e de onde veio em `from`), a Constelação (`constellation`, pontos de 0 a "
                          "1: os seis eixos de nascença em `born` e os de agora em `now`, as Marcas em `stars`, as Paixões em "
                          "`passions` e a cor do Juramento em `color`) e a biografia (`biography`, as frases da vida dele em "
                          "ordem, cada uma com `at` e `kind`). É só leitura: nada nela muda o que ele faz. O dia da Mente fica em "
                          "`pet.mind_day`: as lições de luta esperando o sono (`draft`, com quantas em `n`), a última noite "
                          "(`night`, as ligações que mais mudaram em `moved`; `why` = `sono` ou `cansaco`, quando firmou sem "
                          "dormir) e os Hábitos (`habits`, o valor que ele espera de cada situação; `resultado` vai de −1, "
                          "espera perder, a +1) e as lutas que dá para ensinar (`teach`, veja `POST /api/pet/ensinar`). O Vínculo fica em "
                          "`pet.vinculo`: as quatro barras de 0 a 100 (`bars`: a Confiança, o Afeto, o Respeito e a Autonomia, dos "
                          "últimos `window_days` dias), a Lealdade (`loyalty`, o valor e a palavra), os Costumes que já têm nome "
                          "(`habits`) e o quanto o Vínculo mexe na teimosia agora (`stubborn_shift`, de −0,25 a +0,35)."),
    ("GET", "/api/pet/openapi"): ("Ler", "Este contrato", "Leia quando `info.version` mudar: rota, ação ou campo novo."),
    ("GET", "/api/pet/manual"): ("Ler", "O manual do jogador",
                                 "As regras de cada sistema, com os números de agora (o mesmo texto da página, em Mais → Manual). "
                                 "`formato=md` traz o manual inteiro em Markdown; sem ele, as seções em JSON, cada uma com o "
                                 "que um programa precisa saber em `api`. Releia quando `version` mudar."),
    ("GET", "/api/pet/changelog"): ("Ler", "O histórico de publicações",
                                   "As mesmas notas de Mais → Changelog. Lista por data de publicação, da mais recente à mais antiga."),
    ("GET", "/api/pet-chat"): ("Chat", "Ler o chat geral",
                              "As mensagens mais novas, da mais antiga à mais recente: pelo token, 30 (`limit` vai de 1 a 200). "
                              "Com `after` = o `last_id` da leitura anterior, vêm só as que chegaram depois, e `removed` lista "
                              "as já lidas que foram apagadas. `more` = true quer dizer que havia mais novas que o `limit` "
                              "(as mais antigas ficaram de fora). `to_me` marca quem mencionou um bichinho seu. "
                              "`mentions` é um mapa das referências resolvidas pelas chaves da mensagem (como `#praca`). "
                              "`speaker` traz o ID e o nome do bichinho ao enviar; o retrato (`sprite`) só com `sprite=1`. "
                              "`author` é o nome do bichinho. Mensagens antigas podem vir sem esses dois campos. "
                              "`mine` é autoria pela sua conta, e `can_delete` indica se você pode apagá-la."),
    ("GET", "/api/pet-chat/mentions"): ("Chat", "Buscar uma menção",
                                       "Envie o prefixo no parâmetro `q`: `@` e ao menos dois caracteres do nome de um bichinho de perfil público, "
                                       "`#` para um lugar (codifique como `%23` na URL), `!` para um chefão ou `%` para uma "
                                       "peça do seu baú (codifique como `%25`). Após `%`, escreva parte do nome para filtrar. "
                                       "Use o campo `tag` da sugestão no texto, como `@bicho-42`. A sugestão traz `label` com o nome "
                                       "visível, `pet_id` para identificar nomes iguais e `sprite` para o retrato. Para uma peça, "
                                       "a sugestão traz `item_id` e `item` com a ficha."),
    ("POST", "/api/pet-chat"): ("Chat", "Enviar ao chat geral",
                               "Com um bichinho ativo, mande `text` com até 280 caracteres. Vale o mesmo limite da página: 10 mensagens por minuto "
                               "por conta (429 quando exceder). Para compartilhar um equipamento ou uma relíquia, inclua a `tag` "
                               "sugerida (`%item-ID`). O servidor exige que a peça seja sua. A resposta traz o `id` da mensagem publicada."),
    ("GET", "/api/pet-chat/{message_id}/items/{item_id}"): ("Chat", "Ver uma peça compartilhada",
                                                            "Passe o ID da mensagem e o `item_id` da menção. Abre a ficha atual "
                                                            "daquela peça. Se a mensagem for apagada ou a peça sair do baú, retorna 404."),
    ("DELETE", "/api/pet-chat/{message_id}"): ("Chat", "Apagar uma mensagem própria",
                                             "Use o `id` da mensagem. Um token só apaga as mensagens da conta que o criou. "
                                             "A resposta de sucesso traz `deleted: true`."),
    ("GET", "/api/ideas"): ("Sugestões", "Ler a caixa de sugestões",
                           "As ideias de todas as contas, as mais votadas primeiro (`order=novas` traz as mais recentes). "
                           "Leia antes de mandar uma: se a ideia já está na caixa, não repita. Cada uma traz o `status` e a "
                           "`reply` da equipe. `left_today` diz quantas você ainda pode mandar hoje e `limits` os tamanhos. "
                           "Pelo token, votar, decidir e apagar ficam de fora: são da página."),
    ("POST", "/api/ideas"): ("Sugestões", "Mandar uma sugestão",
                            "Mande `text` com 10 a 400 caracteres: uma melhoria concreta para o cardline, com o porquê. "
                            "Vale o limite da página: 5 por dia por conta (**400** quando passar, com a frase). "
                            "Responde **201** com a caixa de novo (a sua é a mais nova em `ideas`, com `mine: true`). A equipe "
                            "decide pela página, e a resposta dela aparece em `status` e `reply`."),
    ("GET", "/api/pet/defense"): ("Lugares e defesa", "A defesa de onde ele está",
                                  "O nível, o recorde, o time e os postos, o que rendeu desde a última vez (`away`), as últimas "
                                  "rodadas (`log`) e se está segurando o muro (`holding`: o time de agora não passa do nível). "
                                  "A defesa é ao vivo desde 09/12/2026: vem sempre `live` (`live.fight` é `levas:<lugar>` nas levas, "
                                  "ou a Reunião e o chefão quando estão lá). A rodada é a mesma para todos (`replay_since` é "
                                  "o começo dela), o time é todo mundo no lugar (`team[].anon`: de quem você não vê, sem nome) e "
                                  "`team[].join`/`leave` dizem o segundo em que alguém entrou ou saiu. Nas levas, `room` diz o nível "
                                  "da sala (`level`: o mais alto entre as contas que não estão no muro), o seu (`mine`), se a sala "
                                  "parou no seu muro (`walled`) e quantas contas estão nela (`accounts`): vencendo, toda conta até o "
                                  "nível da sala sobe um. Na caça, passa com alguém de pé (`replay.lives` > 0) e até "
                                  "`replay.survivor_limit` monstros vivos (`replay.leaks`). O limite aumenta com a maior Defesa equipada "
                                  "entre quem está de pé, por faixas, até metade da leva prevista. `replay.survivor_limits` registra "
                                  "[segundo, bichinhos de pé, limite] a cada mudança. `wall.survivor_limit` guarda o limite da tentativa "
                                  "perdida, junto com os monstros que sobraram (`wall.leaks`). `wall.shut_out` diz quantos protegidos "
                                  "contra o elemento do seu bichinho passaram nessa tentativa (`wall.shut_label`, o elemento): o golpe e o "
                                  "poder dele não os ferem, e um amigo de outro elemento ou um combo derruba. Em `bestiary`, a leva "
                                  "protegida traz `you`, o texto com o nome e o elemento dele." + CHARGE_REPLAY + " `reinforcement` indica a meta, "
                                  "o prazo e os amigos chamados. `reunion.command` indica o foco de grupo e se você pode mudá-lo, "
                                  "e `reunion.command_have` mostra quantos Berrantes de comando você tem. `reunion.phase` é 1 (os três filhos) ou 2: "
                                  "com a oferenda das doze relíquias (`reunion.offering`, `POST /api/pet/reuniao/oferenda`) e os três caídos dentro da janela, `reunion.queen` traz a Rainha das Doze (`state`: preparo, luta, caiu ou "
                                  "foi_embora; `descends_at`, `ends_at`, `heads[]` na ordem em que os filhos caíram, cada uma com o momento do filho "
                                  "(`moment`), a resposta que a cansa (`answer`, `answer_label`) e o que encerra o momento (`end`), `head` a cabeça de agora, `hp`, "
                                  "`hp_max` e `text`), e `reunion.prize.queen` diz o prêmio dela. Na Reunião, no chefão de "
                                  "evento, no chamado do covil e na Rainha das Doze, a reprise é a da luta solta (`replay.free`; no chefão, "
                                  "`replay.moments` traz o momento dele; na Reunião, `replay.moments_bro` traz o de cada irmão, com o `k` dele; a Sombra Faminta sai do escuro para comer: `replay.meals` traz cada refeição, [começo, k, fim, \"comeu\" ou \"espantada\"], e `replay.scares` quem a espantou, [segundo, k, bichinho, a cura perdida]; o ferrão do Escorpião-rei deixa o efeito \"veneno\" em `replay.fx`, e o que o veneno pinga vem em `replay.hits` com o golpe \"veneno\"; o combo que racha a casca do Golem vem em `replay.cracks`, [segundo, k, bichinho]; o raio da Ave-trovão vem em `replay.hits` com o golpe \"raio\", em todo o time, e o choque dele, no mais frágil, é o efeito \"stun\" em `replay.fx`; o sopro do Dragão de Brasa vem em `replay.breaths`, [segundo, k, bichinho, 3 ou 1]: 3 é o fogo triplo em quem chegou perto sem provocar, 1 o fogo que quem provoca segurou; as pontas de gelo do Mamute vêm em `replay.hits` com o golpe \"gelo\", e o pé no gelo de quem estava em volta é o efeito \"frost\" em `replay.fx` (o golpe mais devagar, à parte do enrosco da Nevasca); o da frente fica com o \"stun\"); na Rainha das Doze, o chefão da reprise é a forma da fase dela, e `replay.opened` é o segundo "
                                  "em que a cabeça nova cansou nesta rodada (a resposta do time: dali em diante, sem a imunidade). O chefão da Rainha "
                                  "(`defense.boss.queen`) traz `head`: `state` (presa ou exposta), `moment`, `answer`, `answer_label`, `end`, `since` (o "
                                  "começo da fase) e `opened_at` (quando cansou); presa, `immune` e `until` dizem a imunidade e o teto dela. "
                                  "`reprise` (opcional, `chefao:<slot>`: o `result.fight` de `POST /api/pet/lair`) pede a luta do chamado "
                                  "que caiu antes de você buscar a defesa: até 100 s depois da queda, vem a rodada dela do começo, com "
                                  "`defense.reprise` (`fight` e `fell`, o segundo da queda), `replay_since` igual a agora e `round` até o "
                                  "tombo. Fora disso o parâmetro não muda nada."),
    ("GET", "/api/pet/ao-vivo"): ("Lugares e defesa", "A luta ao vivo (SSE)",
                                  "Um `text/event-stream` com um evento `luta` (`place`, `ver`) a cada mudança na luta do lugar "
                                  "dele: alguém chegou, saiu ou trocou o foco, ou uma rodada fechou. Busque `GET /api/pet/defense` de "
                                  "novo quando `ver` mudar. Com `lugar=arena`, a Arena: quem chegou ou saiu do ciclo de agora; busque "
                                  "o ciclo (`pet.arena_round.battle`) em `GET /api/pet/battles/{id}`. Fora da Arena vem também o evento "
                                  "`cena` (`place`, `ver`) quando outro bichinho do lugar cuida, treina, veste ou aprende um talento: "
                                  "`GET /api/pet` traz o efeito em `pet.scene.others[].shown` (`fx`, o mesmo da resposta de quem agiu, "
                                  "e `ago`, os segundos desde que começou), por alguns segundos. A conexão fecha sozinha em 10 "
                                  "minutos; reconecte. Opcional: quem lê de tempos em tempos não precisa dele."),
    ("POST", "/api/pet/defense/post"): ("Lugares e defesa", "Arrumar o time nos postos",
                                        "Só no Forte (o único lugar com posto desde 09/12/2026). `slot` de 0 a 3; `pet` é o seu ou o de "
                                        "um ajudante (sem ele, o seu). Na sala de todos, vale a arrumação da conta que dá o nível da sala. "
                                        "Use quando o boletim mostrar monstrinhos chegando no cristal."),
    ("POST", "/api/pet/defense/intent"): ("Lugares e defesa", "Concluir a interação sorteada na Praça",
                                          "Quando a tela da defesa oferecer uma interação no intervalo entre levas, mande o "
                                          "`round` dela."),
    ("POST", "/api/pet/defense/claim"): ("Lugares e defesa", "Resgatar a peça de um marco da defesa",
                                         "Os marcos (2.000, 4.000, 6.000) de um lugar já vencidos e não resgatados."),
    ("POST", "/api/pet/chests/open"): ("Lugares e defesa", "Abrir os baús de um lugar",
                                       "O prêmio já está no bolso; abrir mostra o que veio e tira o baú do chão. "
                                       "Com `chest_id`, abre apenas aquele baú no lugar e só se ele for seu. A Grande Ruptura expõe "
                                       "o resultado em `chests[].ruptura`. A Reunião dos Filhos "
                                       "traz `chests[].contributions`, uma lista de `ReunionContribution` igual à do relato no diário; a arca da Rainha da Reunião "
                                       "(`reunion_queen: true`, a fase 2) traz a mesma lista para a luta dela, com `heads` (as cabeças na ordem), `fell`, "
                                       "`present` (você estava na queda) e `egg_hatched` (ela chocou o seu ovo da Reunião). `chests[].dusted` lista "
                                       "o que virou pó com o baú de itens cheio (`name`, `rarity`, `rarity_label`, `level` e `new`). `chests[].eggs` traz o ovo "
                                       "que veio, como em `eggs` do `GET /api/pet`, mais `hatched` (já aberto na chocadeira)."),
    ("GET", "/api/pet/lair"): ("Chefões", "O covil", "A mecânica da semana e, de cada chefão, o grau aberto, os vencidos, a relíquia e "
                                  "os graus perto da beira com o custo e o prêmio de cada um (`part`: a parte do prêmio grande inteiro que o grau "
                                  "paga, já aplicada às quantidades e à chance do item; `relic`, `egg` e `stone`, o bônus da semana, vêm inteiros "
                                  "no grau já vencido e com a parte a mais no grau novo, que paga mais que o já vencido; a comida do grau novo "
                                  "também vem na parte dele). Cada grau é `step` níveis de "
                                  "defesa acima do anterior (10, desde 08/12/2026); do 11 em diante, o `roman` vem em algarismos. "
                                  "`cake.per_rare` diz quantos Bolos de festa valem cada rara que falta, com `use_cake`. "
                                  "O equipamento do prêmio sai com 90% do nível de defesa do grau, até o teto do bichinho, em qualquer lugar."),
    ("GET", "/api/pet/eventos"): ("Chefões", "A agenda dos eventos",
                                  "A mesma para todo mundo. `now`: o que está acontecendo agora (o chefão de evento, o da Trombeta do "
                                  "Desafiante (`kind` = `trombeta`), a Reunião dos Filhos, a Noite da Arena e os chamados no covil e a Rainha que estão no campo; a Rainha "
                                  "que a Reunião trouxe vem com `reunion: true` e sem `by`), cada um com "
                                  "`kind`, `place`, `starts_at`, `ends_at` e, nos chefões, `bosses[]` com `hp_pct` e `down`; no chamado, "
                                  "`tier`. No covil e na Trombeta, `by` diz quem chamou: `pet` (o bichinho), "
                                  "`handle` (o @, só quando a conta é visível para você) e `mine` (foi a sua conta). Quem caiu sai de `now`. `next`: o que começa nos próximos "
                                  "sete dias (até `until`), do mais perto para o mais longe. `experimental: true` marca a sessão do painel da "
                                  "equipe (para validar o jogo), com a `power` dela; `experimental_text` explica. "
                                  "`rupture` traz `announced`, `active` e `last` com horários, frentes, levas, chefão final e relatório. "
                                  "Antes da prévia, `upcoming` informa `starts_at`, `ends_at` e `preview_at` da edição semanal prevista. "
                                  "Cada frente traz `waiting`, `health_pct`, `reinforcements` e `extra_enemies_pct`. "
                                  "O relatório inclui `order`, `pulses`, `players`, `podium`, `leaders`, `drawn` e `my`. "
                                  "`hora` traz a Hora dos Chefes de agora ou a próxima: `starts_at`, `ends_at`, `live`, `open` (a rota já "
                                  "pode ser montada), `places[]` (o lugar e o chefão de cada um), `route` (a rota do ativo, ou null) e, na "
                                  "de agora, `bosses[]` com `hp_pct` e `down` e `mine` com `falls` e `share`. Em `now` e `next`, a Hora vem "
                                  "com `kind` = `hora` e os doze em `bosses[]`, cada um com `place`. "
                                  "`players` lista a contribuição por conta, com nome e sprite conforme a visibilidade."),
    ("POST", "/api/pet/ruptura/escalar"): ("Chefões", "Escalar o bichinho nas frentes da Grande Ruptura",
                                         "Envia `order`, as frentes da edição anunciada ou em andamento, da primeira à última. "
                                         "No começo, o ativo vai sozinho para a primeira que ainda não foi purificada (acordando, "
                                         "se dormia). Quando a frente onde ele está é purificada, ele vai para a próxima aberta da "
                                         "ordem, mesmo que tenha sido levado à mão para ela. Se a ordem acabar, ele fica onde está. "
                                         "`order` vazia tira a escalação. Devolve `message` e `rupture`, com `lineup` em "
                                         "`announced` ou `active` (`order`, `next`, `last`, `why`, `placed_at`)."),
    ("POST", "/api/pet/ruptura/segurar"): ("Chefões", "Votar para segurar uma frente da Grande Ruptura",
                                         "Envia o `place` da frente em que o bichinho está defendendo. Com 13 vitórias ou mais "
                                         "e antes de a última leva iniciar, a maioria presente pode adiá-la em 100 s. Até três "
                                         "ciclos de espera por frente, dentro do mesmo prazo geral. Devolve `message` e `rupture`."),
    ("POST", "/api/pet/lair"): ("Chefões", "Chamar o chefão do lugar num grau",
                                "Custa comida (a comum do lugar e a rara do elemento do chefão); ele fica uma hora no campo. Chame o grau que o boletim do chefão "
                                "mostra que o time consegue derrubar. `use_cake` é opcional (padrão `false`). Com `true`, o Bolo de festa completa "
                                "todas as raras que faltarem no custo total, mesmo em salto: `cake.per_rare` bolos por rara (2). Sem bolos "
                                "para completar, nada sai da sacola. A comum é obrigatória. `result.spent` "
                                "informa o que saiu da sacola, incluindo `bolo` se foi gasto. "
                                "`tier` vai até `jump` graus acima do "
                                "melhor (o salto): ele come a comida de cada grau do caminho e, se cair, paga o prêmio de cada um; "
                                "`GET /api/pet/lair` traz os saltos de cada chefão em `jumps` (a comida e o prêmio somados; `stone`, `relic` e `egg` são a chance de ao menos um). "
                                "`result.fight` é a luta dele (`chefao:<slot>`): mande em `GET /api/pet/defense?reprise=` para ver a luta "
                                "mesmo que ele caia antes da busca. "

                                "Os números são do prêmio cheio: quem chamou leva metade garantida e a outra metade pela participação "
                                "do bichinho na luta (o dano, o que segurou e o que ajudou; a arca traz `cut`, a fração do prêmio, quando é menor que 1)."),
    ("POST", "/api/pet/reuniao/oferenda"): ("Chefões", "Oferecer as doze relíquias na Reunião dos Filhos",
                                            "Sem corpo. A Rainha das Doze não se chama avulsa: ela desce só se alguém ofereceu as doze relíquias de "
                                            "chefão com todas as estrelas na Reunião e os três filhos caem até as 21h. Vale do selo no mapa (48 h "
                                            "antes) até a queda do último filho, uma por Reunião: a primeira vale, e a segunda responde 429 com quem "
                                            "já ofereceu. Nada é gasto na hora: as doze só vão se a Rainha cair, e quem ofereceu leva o prêmio dela "
                                            "(o lendário, a chance da relíquia lendária, os fragmentos, os cristais, o pó, a pedra e o ovo lendário) "
                                            "além do da fase 2. O aviso vai ao sino de todas as contas. `reunion.offering` (`by`, `at`, `mine`) diz "
                                            "quem ofereceu; `reunion.offer` (`have`, `need`, `can`) diz se a sua conta pode."),
    ("POST", "/api/pet/reuniao/escalar"): ("Chefões", "Escalar o bichinho na Reunião dos Filhos",
                                           "`on: true` escala o ativo na Reunião anunciada (do selo no mapa, 48 h antes) ou na de "
                                           "agora; `on: false` tira a escalação. Quando ela começa, ele vai sozinho para o lugar dela, "
                                           "uma vez: dormindo, acorda; numa expedição, vai quando voltar; morto, não vai. Escalar com a "
                                           "Reunião em andamento manda na hora. O lugar da fronteira que não abriu para ele abre como "
                                           "na ida à mão, e ele volta quando ela acaba. Mudar de lugar à mão depois vale. A escalação vale "
                                           "para uma Reunião. Devolve a tela, com `result.text`; `pet.reunion.lineup` traz `open`, `on`, "
                                           "`placed_at`, `why` (o que impede a ida agora) e `last` (a ida feita)."),
    ("POST", "/api/pet/reuniao/foco"): ("Chefões", "O foco na Reunião dos Filhos (terça, 16h às 21h)",
                                        "`auto`, `escudo`, `cura` ou `golpe`: em quem os bichinhos da conta batem. Na Reunião "
                                        "de agora, vale do segundo seguinte em diante (o que já passou na rodada fica como foi). "
                                        "O poder pode atingir outros irmãos dentro da área do estouro."),
    ("POST", "/api/pet/reuniao/comando"): ("Chefões", "Mirar com o Berrante de comando",
                                           "Na Reunião ao vivo, mande `focus` igual a `escudo`, `cura` ou `golpe`. "
                                           "Começar uma ordem requer dois irmãos vivos e gasta um Berrante de comando. "
                                           "Só quem tocou pode trocar o alvo ou liberar com `auto`, sem gastar outro. "
                                           "A ordem acaba na queda do alvo. As preferências individuais ficam guardadas."),
    ("GET", "/api/pet/chamado"): ("Chefões", "A prévia do Berrante",
                                  "Quem viria, quanto ajuda e se o time derruba o chefão de evento. Use `defense=true` para a prévia de reforços da defesa travada e "
                                  "`ranch=true` para a do Berrante do rancho (os moradores da conta em `friends`). Na Reunião dos Filhos e na Rainha das Doze "
                                  "(`secret: true`), a prévia não diz se o time vence: `team` e `help` vêm nulos. Só leitura."),
    ("POST", "/api/pet/chamado"): ("Chefões", "Tocar o Berrante",
                                   "Mande `pets` e o `ver` da prévia. Se algo mudou, 409 com a prévia nova, sem gastar. `defense: true` usa um Berrante de reforço no muro; "
                                   "`ranch: true` usa o Berrante do rancho, e `pets` são os moradores (até três)."),
    ("GET", "/api/pet/gear"): ("Cuidar", "O baú de equipamentos", "Os itens, o que cada um faz e quem veste. Vestir e forjar vão pelo `/api/pet/act`. "
                               "No lendário, a qualidade de cada atributo (`bonus[].quality`), a geral (`quality`) e as assimilações possíveis (`assimilate`). O próximo refino vem em `next`: a chance de agora (`chance`), as falhas do item nesse + (`fails`), a chance se esta falhar (`chance_next`), a falha em que ela começa a subir (`grows_at`) e a tentativa que é certa (`sure_at`); os três últimos valem do +10 em diante."),
    ("GET", "/api/pet/talentos/valor"): ("Cuidar", "O valor de verdade de cada talento",
                                         "Os números da Ficha do bichinho ativo (o ataque e a defesa contra o treinador do campo) sem os graus "
                                         "de cada talento e com eles (`talents.CHAVE.now`) e com o próximo grau (`next`), cada número como "
                                         "`[antes, depois]`. O texto do talento diz o que ele promete; isto diz o que muda na luta, depois das "
                                         "faixas e da potência da arena. Sem `now` nem `next`, o talento não mexe na Ficha (age na luta: a área, "
                                         "os efeitos, quem vem nele, a ajuda aos aliados). `base` traz o crítico bruto, o efetivo e quanto bruto "
                                         "custa o próximo ponto. Use antes de gastar um ponto (`talento`). Só leitura; leva uns décimos de segundo."),
    ("POST", "/api/pet/momento"): ("Cuidar", "Responder ao Momento Formador",
                                  "Quando `pet.moments.open` existe: `choice` é a chave de uma das respostas (`open.choices[].key`). "
                                  "Vale uma vez e não tem volta: move os eixos de `pet.identity` e deixa uma Marca. Sem resposta até o "
                                  "prazo, ele decide sozinho, pelo jeito dele. Com `pet`, o de outro bichinho vivo da conta. A resposta "
                                  "é a tela de novo, com o que ficou em `result`."),
    ("POST", "/api/pet/ensinar"): ("Cuidar", "Ensinar uma jogada da reprise",
                                  "O elogio ou a bronca numa jogada de uma luta das últimas 48 horas: `fight` é o `id` de uma luta de "
                                  "`pet.mind_day.teach.fights`, `move` o `i` da jogada (`moves`, a primeira de cada jogada em cada "
                                  "situação) e `verdict` `elogio` ou `bronca`. Até `teach.per_day` por dia (o que sobra em "
                                  "`left_today`), uma vez por jogada, e cada vez menos na mesma jogada e situação. Ensina, não "
                                  "programa: entra no rascunho do dia e firma quando ele dorme. Com `pet`, o de outro bichinho vivo da "
                                  "conta. A resposta é a tela de novo, com o que ficou em `result`."),
    ("POST", "/api/pet/juramento"): ("Cuidar", "Fazer o Juramento do adulto",
                                    "Quando `pet.moments.oath.open` é verdadeiro (do adulto em diante, uma vez só): `oath` é uma "
                                    "das chaves de `oath.choices`. Não tem volta e não dá força: muda o que ele valoriza e, com "
                                    "isso, o jeito dele (`changes`). Com `pet`, o de outro bichinho vivo da conta. A resposta é a "
                                    "tela de novo, com o que ficou em `result`."),
    ("GET", "/api/pet/comportamento"): ("Ler", "O comportamento: o que pesa nas decisões, as tendências e o ensino",
                                        "Do bichinho ativo ou, com `pet`, de outro da conta (o rancho, a reserva, o salão). `influence` é o mapa "
                                        "de hoje: em cada lugar, se a rede decide jogadas (`brain`) e o que a natureza, o aprendido e o ensino "
                                        "alcançam (só a arena, o desafio e o treino de luta têm jogadas da rede; o elogio e a bronca só ensinam "
                                        "o obedecer e o teimar do treino). `probe` é a sonda: a rede dele nas mesmas situações de luta "
                                        "(`situations`, cada uma rodada `salts` vezes, descansado e alimentado) em três camadas, `neutro` (a mesma "
                                        "rede sem temperamento nem elemento), `natureza` e `agora` (com o que aprendeu); em `tendencies`, a fração "
                                        "de cada tendência (`share`), a do neutro, quanto vem da natureza e do aprendido e se a diferença passa do "
                                        "ruído (`clear`, `nature_clear`, `learned_clear`). A sonda é determinística: compare dois bichinhos por "
                                        "ela. `decisions` traz as decisões de luta dos últimos `window.days` dias, por lugar: o que a rede escolheu "
                                        "(`chose`, `quieta` quando nada passou do mínimo), o que valeu (`applied`), as trocas pela regra "
                                        "(`overrides`; `jeito` é a troca que um traço de nascença ou uma Marca fez), a parte que foi escolha dele (`own`) e a guarda com o parceiro perto (`with_mate`); "
                                        "abaixo de `window.min_sample` (`enough` falso), a amostra é pequena para falar em tendência. `teaching` "
                                        "traz o ensino por origem (`by_origin`: quantas vezes, a recompensa somada e as ligações que mais "
                                        "mudaram, `fight` quando a ligação leva a uma jogada de luta) e os últimos elogios, broncas e mini jogos "
                                        "(`recent`, com a decisão do treino a que se ligaram, `did`). Só leitura; leva cerca de um segundo."),
    ("GET", "/api/pet/looks"): ("Cuidar", "A vitrine do visual", "Só aparência; não muda a força."),
    ("GET", "/api/pet/feira"): ("Cuidar", "A feira", "As barracas, os preços e o estoque do dia do ferreiro. Comprar exige ele na feira (`ir` `feira`)."),
    ("GET", "/api/pet/ranch"): ("Ler", "Os bichinhos que a conta vê, e a liga do dia", "Para achar com quem brincar, a quem presentear e quem desafiar."),
    ("GET", "/api/pet/arena/noite"): ("Ler", "O resultado da Noite da Arena", "A última Noite que acabou (até 8 dias): em `players`, o "
                                      "painel de cada conta, somado dos ciclos (`dano`, `levado`, `curado`, `dps`, `por_tipo`, `poderes`, "
                                      "`combos`, `quedas`, `vivo` em segundos, `pontos`, `rank`); em `ranks`, os rankings `dano`, `levado` e "
                                      "`curado`, cada linha com o índice em `players`, a posição e o valor (o seu sempre vem). Quem a conta "
                                      "não vê vem sem `owner`. Cada um traz o `sprite` e, em `replay`, o ciclo de mais pontos dele para a "
                                      "reprise (em `/api/pet/battles/{id}`), em `acoes` os abates, as ajudas, o time e o último em pé (os pontos de cada um "
                                      "em `points_rule`) e, em `premio`, o que o baú dele deu; `prize` é o seu prêmio (`state`: fechado, aberto, sem_bau, "
                                      "fora, a_caminho, ao_abrir; as moedas, o pó, a pedra e os itens) e `item` o item da Noite (`sure`, "
                                      "os pontos, o mínimo e para quem foi). 404 sem Noite acabada."),
    ("GET", "/api/pet/battles/{battle_id}"): ("Ler", "Uma luta guardada", "A reprise e o placar de uma luta da Arena (o `link` da linha do diário). "
                                              "No ciclo de agora (`live`), o placar vem vazio até o ciclo acabar, e a reprise "
                                              "traz quem chegou e saiu no meio (`replay.joins`, `replay.leaves`)." + CHARGE_REPLAY),
    ("GET", "/api/pet/{pet_id}"): ("Outras contas", "A ficha de um bichinho: de outra conta ou um seu fora do ativo",
                                   "De outra conta: o que dá para ver dele e o que o seu pode fazer com ele. Um seu (o morador, "
                                   "o da Arena, o da expedição ou o da reserva): a ficha só para ler (`mine: true`), com a "
                                   "energia, o nível, o XP, as forças, o que espera a vez de ativo (`waits`) e o preço da troca "
                                   "(`swap_cost`, `swaps_today`, `swap_to`). Leia por aqui em vez de trocar o ativo."),
    ("POST", "/api/pet"): ("Monstrinhos da conta", "Nascer",
                           "Sem nenhum monstrinho: o ovo do rancho (só `name`). Com `run_id`, uma pipeline vira monstrinho "
                           "(com um ativo, ele vai para a reserva)."),
    ("PATCH", "/api/pet"): ("Monstrinhos da conta", "Mudar o nome do ativo", "Um nome que uma pessoa daria."),
    ("POST", "/api/pet/eggs/open"): ("Monstrinhos da conta", "Abrir um ovo guardado",
                                     "A chocadeira do rancho; o bichinho nasce na reserva. O ovo da Reunião com `warm` (em `eggs[]` da tela: `until` e "
                                     "`text`) está esquentando até a Rainha das Doze cair ou ir embora, e abrir antes responde 400 com o texto."),
    ("POST", "/api/pet/eggs/name"): ("Monstrinhos da conta", "Dar nome ao que nasceu na reserva", "Depois da chocadeira e da fusão."),
    ("POST", "/api/pet/swap"): ("Monstrinhos da conta", "Trocar o ativo",
                                "Corpo `{pet_id, cost}`. O bichinho (da reserva ou do rancho, não em expedição) vira o ativo, e o "
                                "ativo fica no lugar dele: na reserva, na vaga do rancho (com o ofício do elemento dele) ou no "
                                "posto da Arena (`swap_to`). A primeira troca de cada bichinho no dia é grátis; as seguintes custam "
                                "moedas do bolso, dobrando a cada uma, e voltam a zero à meia-noite. `cost` precisa ser o "
                                "`swap_cost` da hora (pode omitir quando é 0); preço diferente responde 409 com o preço novo. "
                                "A resposta traz `swap`: `paid`, `went` e `text`. Para só ler um bichinho, use `GET /api/pet/{pet_id}`."),
    ("POST", "/api/pet/release"): ("Monstrinhos da conta", "Despedir um da reserva", "Ele vai para o salão e deixa cristais. Não volta."),
    ("POST", "/api/pet/fuse"): ("Monstrinhos da conta", "Fundir dois do salão", "Viram um ovo; custa fragmentos de chefões."),
    ("POST", "/api/pet/retire"): ("Monstrinhos da conta", "Despedir o ativo", "Ele vai para o salão e deixa a herança. Não volta: só com motivo."),
    ("POST", "/api/pet/act"): ("Cuidar", "Uma ação: cuidar, ir, comprar, equipar, o rancho",
                               "A ação mais usada. O catálogo de `action` e do formato de `arg` está no esquema `PetAct` "
                               "(`x-actions`). A resposta é a tela de novo, com o que aconteceu em `result`."),
    ("POST", "/api/pet/train"): ("Cuidar", "Treinar uma força",
                                 "Gasta energia, e ele pode teimar. Com `solo: true` a nota sai do foco dele, sem o mini jogo; "
                                 "sem, `result.game` traz o mini jogo, terminado em `/api/pet/train/finish`."),
    ("POST", "/api/pet/train/finish"): ("Cuidar", "Terminar o mini jogo", "Mande o `token` do começo e a nota de 0 a 1."),
    ("POST", "/api/pet/spar"): ("Cuidar", "Medir com o treinador",
                                "`ataque` ou `defesa`: uma rodada simulada, sem gastar nem render. Use para comparar antes e "
                                "depois de trocar item ou talento. No ataque, a ficha traz `power_s`: de quantos em quantos "
                                "segundos o poder sai batendo sem parar (a garra enche no ritmo do centro, então a velocidade "
                                "não o acelera); `every` é o preço da garra em golpes. A reprise vem dentro de `result`." + CHARGE_REPLAY),
    ("POST", "/api/pet/{pet_id}/cheer"): ("Outras contas", "Torcer por um bichinho", "Uma por dia em cada um."),
    ("POST", "/api/pet/{pet_id}/play"): ("Outras contas", "Brincar junto", "No mesmo lugar, uma vez por dia em cada par."),
    ("POST", "/api/pet/{pet_id}/gift"): ("Outras contas", "Dar uma comida de presente", "A comida da sua sacola é consumida na hora, com os efeitos e limites normais, mesmo se ele estiver dormindo: guaraná e açaí o acordam; com as outras comidas ele come e volta a dormir. Só comida: o cristal de memória não vai de presente. Um presente por dia em cada um, e o que o seu bichinho dá sozinho ao amigo conta como o de hoje."),
    ("POST", "/api/pet/{pet_id}/battle"): ("Outras contas", "Desafiar",
                                           "5 desafios por dia, até 3 contra o mesmo. Um contra um, sem sair do lugar: a luta de um "
                                           "ciclo da Arena só com os dois (quem cai volta, a areia fecha, vence o último em pé). "
                                           "Quem é desafiado nunca perde nada. O desafio que o seu bichinho faz sozinho ao rival conta nos do dia." + CHARGE_REPLAY),
    ("GET", "/api/notifications"): ("Sino", "Os avisos", "Fome, a volta da expedição, o chefão, o placar da Arena."),
    ("POST", "/api/notifications/read"): ("Sino", "Marcar os avisos como lidos", "Depois de ler."),
    ("GET", "/api/bots/estado"): ("Bots de teste", "Ler se os bots estão pausados",
                                  "Responde `{\"pausado\": true|false}`. O administrador pausa e retoma pela página; o script das contas de teste "
                                  "lê aqui antes de jogar e, com `pausado: true`, não faz a rodada."),
}

# A ação do `/api/pet/act`: grupo, o `arg` e o que ela faz. Toda ação que `pet.act` entende precisa estar aqui.
ACTIONS: dict[str, tuple[str, str, str]] = {
    "comer": ("cuidar", "a comida da sacola (`pet.items`), ou `nectar`", "Enche a comida; a do elemento puxa a afinidade."),
    "carinho": ("cuidar", "`cafune`, `elogio`, `cocegas` ou `abraco`", "Alegria e vínculo. O elogio logo depois de um treino bom ensina."),
    "bronca": ("cuidar", "`olhar`, `voz` ou `castigo`", "Respeito; a bronca logo depois de uma teima ensina. Forte demais machuca."),
    "brincar": ("cuidar", "a brincadeira (`pet.cares`)", "Alegria e prática."),
    "descansar": ("cuidar", "—", "Dorme e recupera a energia; acorda sozinho quando ela enche."),
    "acordar": ("cuidar", "—", "Acorda antes da hora."),
    "treinar": ("cuidar", "a força (`pet.stats`)", "O treino sem o mini jogo (igual a `/api/pet/train` com `solo`)."),
    "ir": ("lugares", "o lugar (`pet.places[].key`): `rancho`, `praca`, `campo`, `feira`, `arena`, os de defesa e os da fronteira",
           "Muda de lugar; a defesa de lá começa a contar. Na `arena`, ele luta os ciclos sozinho."),
    "voltar_chamado": ("lugares", "—", "Sai do chamado de um amigo e volta para onde estava."),
    "voltar_rancho": ("lugares", "o número do morador", "Tira o morador do chefão do Berrante do rancho: ele volta para o rancho e não é chamado de novo naquele chefão."),
    "comprar": ("feira", "o item da quitanda ou do boticário (`/api/pet/feira`)",
                "Só com ele na feira. Na feira, 30 minutos sem comprar fazem ele voltar sozinho para onde estava (cada compra recomeça a conta). O remédio comum tem sua própria cota de dois por dia. O forte e o tônico dividem outra cota de dois. No nível 8 do boticário, cada cota ganha uma terceira compra, pelo triplo da segunda. "
                "O preço dobra a cada compra na mesma cota. Energéticos também têm limite diário e preço crescente. "
                "A comida rara de cada elemento sai três vezes por dia (quatro no nível 9 da quitanda, oito no 10), cada uma pelo triplo da anterior (da quinta do dia em diante, o triplo de novo); "
                "`items[].daily` diz o limite do dia e `items[].left` quantas ainda há."),
    "vender": ("feira", "a comida", "A quitanda compra de volta pelo preço mostrado."),
    "ferreiro": ("feira", "o id do estoque do dia", "Compra um equipamento do ferreiro. `smith[].upgrade` diz se o nível passa o do item vestido no mesmo lugar (`smith[].worn_level`)."),
    "investir": ("feira", "a barraca", "Sobe o nível da barraca."),
    "encomenda": ("feira", "`tipo:gema` (opções depois de `:`)", "Encomenda um item de conjunto."),
    "aposta": ("feira", "o tipo", "Sorteia um item no ferreiro."),
    "pedra_ferreiro": ("feira", "—", "A pedra de proteção do ferreiro (uma por semana)."),
    "dispensar_reforcos": ("lugares", "—", "Manda os reforços da defesa voltarem ao lugar de origem."),
    "berrante_reforco": ("feira", "—", "Compra um Berrante de reforço, com cota de um por dia."),
    "berrante_comando": ("feira", "—", "Compra um Berrante de comando, com cota de um por dia."),
    "berrante_rancho": ("feira", "—", "Compra o Berrante do rancho (ferreiro nível 7, 300 mil moedas, um por semana)."),
    "berrante": ("feira", "—", "Compra o Berrante de laço (um por semana)."),
    "trombeta": ("lugares", "—", "Toca a Trombeta do Desafiante (o prêmio do campeão da Noite da Arena) onde o ativo está: um chefão de evento para "
                 "todos, por uma hora, fora das janelas do evento da agenda (ou depois que ele caiu). Se ele cair com a conta batendo, o baú dela traz um épico ou melhor."),
    "elixir": ("feira", "vazio (o do avesso), `molde` ou `esquecimento`", "Compra um elixir do boticário, um de cada por semana: o do avesso (nível 6, troca os elementos), "
               "o do molde e o do esquecimento (400 mil moedas cada, em qualquer nível; `elixirs` em `GET /api/pet/feira`)."),
    "molde": ("crescer", "as partes, `forca:3,vida:1` (só as que recebem; proporcionais)", "Bebe o Elixir do molde: o investido das forças "
              "(`pet.molde.stats[].invested`) vira treinos pela taxa de cada força (`rate`: o talento vezes o elemento da natureza) e entra "
              "nas forças pedidas pela taxa delas; o que fica (`base`, o nascer e os níveis) não muda."),
    "bau": ("feira", "o tamanho (80, 100, 120, 140)", "Aumenta o baú de equipamentos, uma vez por tamanho."),
    "avesso": ("cuidar", "—", "Bebe o Elixir: o par de elementos se inverte; outro gole volta."),
    "estilo": ("feira", "`comprar:CHAVE`, `usar:CHAVE` ou `tirar:CHAVE` (`/api/pet/looks`)", "Só aparência."),
    "talento": ("crescer", "`chave:grau`, o grau que vai aprender (ex.: `brilho:3`); no grau V com duas versões, `chave:5:versao`",
                "Gasta um ponto na árvore de golpe, tanque, arcano ou suporte. As versões disponíveis vêm na ficha. O grau III pede antes o 1º nó de atributo dele; o IV e o V, o 2º. "
                "O grau III de um talento de outro galho pede 20 pontos no galho dele. A pedra-chave (`tier` `pedra`, ex.: `atirador:1`) tem um grau só, custa `cost` pontos e pede `need` pontos no galho."),
    "atributo_talento": ("crescer", "`chave:etapa:atributo`, a etapa de 1 a 4 e um dos dois atributos do ramo (ex.: `brilho:1:inteligencia`)",
                         "Gasta um ponto: soma no atributo e destrava os graus seguintes do talento; o 4º completa o talento e libera a próxima escolha única."),
    "caminho": ("crescer", "a escolha única oferecida (`pet.talents.path_offer`)", "A escolha única a cada dez pontos."),
    "refazer": ("crescer", "—", "Bebe o Elixir do esquecimento (`pet.talents.respec.have`): refaz a árvore e as escolhas únicas. "
                "Com `pet.talents.tree.free_reset`, o refazer é grátis (uma vez na vida, pela troca da árvore) e não gasta o elixir."),
    "habilidade": ("crescer", "a chave de uma habilidade do galho dele (`pet.talents.ability.options[].key`, ex.: `furia`)",
                   "Escolhe a habilidade da build (golpe, arcano ou tanque). Trocar é livre; vale na luta quando o galho tem "
                   "`pet.talents.ability.need` pontos (`unlocked`)."),
    "lembranca": ("crescer", "o talento herdado oferecido (`pet.memory.options`)", "Aprende um talento do bichinho anterior."),
    "vestir": ("equipamento", "o id do item; `ID@MORADOR` veste num morador", "Veste (troca o que está no lugar)."),
    "tirar": ("equipamento", "o id do item, ou vazio para tirar tudo; `ID@MORADOR` no morador", "Tira o item."),
    "forjar": ("equipamento", "`ID`, `ID:pedra`, `ID:volta` ou `ID:pedra:volta` (`pedra`: uma pedra segura o item se falhar do +10 em diante; `volta`: do +10 ao +50, tantas pedras quanto o + que se tenta seguram o + de agora se falhar; as duas só se gastam na falha)",
               "Refina o item (+1); pode falhar. Do +10 em diante o item se lembra das falhas em cada +, e a chance sobe até ser certa (`next` em `GET /api/pet/gear`)."),
    "desmontar": ("equipamento", "`ID` ou `ID,ID,ID`", "Desmonta em moedas e pó."),
    "elevar": ("equipamento", "o id do item", "Sobe o nível do item, com pó."),
    "cubo": ("equipamento", "o id do item", "Três do mesmo tipo e raridade, com cristais, viram a raridade seguinte."),
    "efeito": ("equipamento", "o id do item", "Troca o efeito único, com cristais."),
    "trocar_pedra": ("equipamento", "`ID` ou `ID:proteger` (o custo em `GET /api/pet/gear`, `items[].gem`; a comida rara de cada elemento em `gems`)",
                     "Troca a pedra do lendário por uma sorteada entre as outras (a ressonância segue a pedra), com a comida rara do elemento da pedra de agora, cristais e moedas; pode falhar, e sem a proteção (10 pedras) pode partir o item."),
    "assimilar": ("equipamento", "`RECEPTOR:DOADOR:ATRIBUTO` (as opções, com a prévia e o custo, em `GET /api/pet/gear`, `items[].assimilate`)",
                  "Passa a qualidade de um atributo de um lendário para o mesmo atributo de outro lendário do mesmo tipo, quando a do doador é maior. "
                  "O doador (fora de uso) some; o resto do receptor fica igual; não falha; gasta moedas, pó e cristais. A qualidade de cada atributo "
                  "do lendário está em `items[].bonus[].quality` (0, 25, 50, 75 ou 100) e a geral em `items[].quality` (`overall`, `perfect`)."),
    "estrela": ("equipamento", "o id da relíquia", "Sobe uma estrela da relíquia, com fragmentos."),
    "salvar_equipamento": ("equipamento", "o nome (até 24 letras)", "Salva o que ele veste (até 3)."),
    "usar_equipamento": ("equipamento", "o índice do salvo (0, 1, 2)", "Veste o salvo de uma vez."),
    "apagar_equipamento": ("equipamento", "o índice do salvo", "Apaga o salvo."),
    "rancho": ("rancho", "`capsula` (a grátis), `girar` (2.000 moedas) ou a arrumação de um item", "A máquina e os itens do rancho."),
    "morador": ("rancho", "`por:ID` ou `tirar:ID`", "Põe um da reserva para morar no rancho, ou tira. O morador descansa em casa: "
                "`pet.residents.list[].energy` sobe de 0 a 100 em `pet.residents.rest_h` horas (8 sem item, até 4 com os itens de descanso); "
                "na reserva, a energia fica parada. Trocar por um morador (`/api/pet/swap`) é o rodízio de treino: o ativo "
                "fica na vaga dele. Tirar um morador que está na Arena tira ele da Arena também."),
    "expedicao": ("rancho", "`destino:ID` (ex.: `trilha:12`; os destinos em `pet.trips`)",
                  "Manda um morador numa expedição. `pet.trips[].gives` mostra as chances base. Na Trilha, `kind=remedio` indica o remédio comum. "
                  "O guardião: `pet.trips[].guard.hold` é a força que passa numa sala, e cada sala a mais aceita `guard.k` vezes menos; "
                  "`guard.need` é a força mínima que passa a tempo na duração de base. "
                  "Em `pet.travelers[]`, por destino: `force` (o golpe e o poder do morador, com os itens e o elemento), `need` (a força "
                  "que passa a tempo), `guard` (as salas) e `passes`."),
    "arena_morador": ("rancho", "`ir:ID` ou `voltar:ID`", "Põe um morador para lutar na Arena pela conta, ou o traz de volta. "
                      "Um da reserva também vai (`ir`), se houver vaga no rancho: ele passa a morar e vai lutar no mesmo toque. "
                      "Um lutador por conta. Durante a Noite da Arena, pôr na Arena é escalar, e quem foi escalado não volta antes do fim."),
    "escalar": ("lugares", "o id do ativo ou de um morador", "Escala quem luta pela conta na Noite da Arena (a anunciada, desde 48 h antes, "
                "ou a de agora). Um por conta: escalar outro tira o de antes. Na hora, ele sai sozinho de onde estiver (acordado, e "
                "saindo do chefão ou do covil) e vai para a Arena; durante a Noite fica preso lá (nada de viagem, descanso, troca ou "
                "volta do posto) e só os escalados lutam; no fim, volta sozinho para onde estava (ou para o rancho, se a origem não "
                "vale mais). O morador escalado não começa expedição que volte depois do começo. Escalar durante a Noite manda na "
                "hora. A escala fica em `pet.arena_board.night.lineup`."),
    "desescalar": ("lugares", "—", "Tira a escala da Noite da Arena (antes dela, ou de quem não pôde ir). Quem já está lutando fica até o fim."),
    "rota_hora": ("lugares", "os lugares na ordem, separados por vírgula (`vulcao,pico,praca`)",
                  "Monta a rota do ativo na Hora dos Chefes (a anunciada, desde 48 h antes, ou a de agora): na hora, ele sai sozinho de "
                  "onde estiver e vai ao primeiro chefão de pé da rota, passa ao próximo quando ele cai e, quando a rota ou a Hora acaba, "
                  "volta para onde estava (ou para o rancho). Só os lugares de chefão de evento (`hora.places[].place` na agenda). Mandar o "
                  "ativo com `ir` durante a Hora tira a rota. A rota fica em `hora.route` de `GET /api/pet/eventos`."),
    "sem_rota_hora": ("lugares", "—", "Tira a rota do ativo na Hora dos Chefes: ele fica onde você deixar."),
}

SCREEN = {("GET", "/api/pet"), ("POST", "/api/pet"), ("PATCH", "/api/pet"), ("POST", "/api/pet/act"), ("POST", "/api/pet/train"),
          ("POST", "/api/pet/train/finish"), ("POST", "/api/pet/spar"), ("POST", "/api/pet/eggs/open"), ("POST", "/api/pet/eggs/name"),
          ("POST", "/api/pet/swap"), ("POST", "/api/pet/release"), ("POST", "/api/pet/fuse"), ("POST", "/api/pet/retire"),
          ("POST", "/api/pet/lair"), ("POST", "/api/pet/reuniao/oferenda"), ("POST", "/api/pet/reuniao/escalar"), ("POST", "/api/pet/reuniao/foco"), ("POST", "/api/pet/chamado"),
          ("POST", "/api/pet/momento"), ("POST", "/api/pet/juramento"), ("POST", "/api/pet/ensinar")}  # as que devolvem a tela

REPORT_FIELDS = {
    "what": "o que a hora conta: `defesa` (a defesa e a caça), `chefao` ou `arena`",
    "place": "o lugar", "hour": "o começo da hora (segundos desde 1970)",
    "map": "defesa: `passagem` (o caminho), `centro` (o Forte) ou `sobrevivencia` (a caça)",
    "rounds": "defesa e chefão: as rodadas da hora", "won": "defesa: as rodadas passadas (cada uma é um nível a mais)",
    "lost": "defesa: as rodadas no muro da conta (a sala tentou o nível dela e não passou, ou esperou nele)",
    "held": "defesa: as rodadas em que a sala lutou no nível de outra conta, sem mexer no seu (não são derrota)",
    "wall_tries": "defesa: das rodadas no muro, as tentativas de verdade (a sala lutou no nível da conta)",
    "wall_secs": "defesa: a soma dos segundos que as tentativas do muro duraram (a média é `wall_secs` / `wall_tries`)",
    "wall_wipes": "defesa (caça): as tentativas do muro em que o time todo caiu",
    "wall_boss": "defesa: as tentativas do muro num nível de chefão",
    "wall_asleep": "defesa (caça): as tentativas do muro em que, no fim, ninguém do time estava acordado na sala (dormiu ou saiu)", "from": "defesa: o primeiro nível passado", "to": "defesa: o último nível passado",
    "lost_from": "defesa: o menor nível em que perdeu", "lost_to": "defesa: o maior nível em que perdeu",
    "monsters": "defesa: os monstrinhos que vieram", "kills": "defesa: os abatidos",
    "leaks": "defesa: os que passaram pela defesa (na caça, os que ficaram de pé no fim)",
    "lives_lost": "defesa: as vidas que os que passaram tiraram", "falls": "defesa (caça) e chefão: as quedas do seu bichinho",
    "team_falls": "as quedas do time inteiro, com as do seu", "combos": "os combos",
    "bosses": "defesa: os chefões da defesa (de dez em dez níveis) vencidos", "boss_last": "defesa: o nível do último chefão vencido",
    "coins": "defesa: as moedas que rendeu", "items": "defesa: os itens que entraram no baú",
    "scrapped": "defesa: os itens que viraram pó com o baú cheio (o que chegou ou o guardado que saiu para ele entrar)",
    "dusted": "defesa: os primeiros que viraram pó, pelo nome (`name`, `rarity`, `level` e `new`: true se era o que chegou)",
    "label": "chefão: quem (e o grau)", "dealt": "chefão: o dano do seu bichinho", "team_dealt": "chefão: o dano do time",
    "cycles": "arena: os ciclos lutados", "points": "arena: os pontos", "abate": "arena: os abates (3 pontos cada)",
    "ajuda": "arena: as ajudas (2 cada)", "time": "arena: os abates de um aliado (1 cada)", "ultimo": "arena: as vezes último em pé (3 cada)",
    "downs": "arena: as quedas", "fighter": "arena: o morador que lutou pela conta (sem ele, o ativo)",
}


def _reachable(path: str) -> bool:
    """Se o token do escopo alcança o caminho (as partes `{x}` valem como um número)."""
    return bool(auth.TOKEN_SCOPES[SCOPE].fullmatch(re.sub(r"\{[^}]+\}", "1", path)))


def routes(app) -> list[tuple[str, str]]:
    """As rotas da API que o token do escopo alcança, (método, caminho)."""
    out = []
    for r in app.routes:
        path = getattr(r, "path", "")
        if path.startswith("/api/") and _reachable(path):
            out += [(m, path) for m in sorted(getattr(r, "methods", ()) or ()) if m != "HEAD"]
    return sorted(set(out))


def spec(app) -> dict:
    """O contrato: o OpenAPI do FastAPI, recortado para o escopo e com o texto de cada rota e de cada ação."""
    keep = [r for r in app.routes if getattr(r, "path", "").startswith("/api/") and _reachable(r.path)]
    doc = copy.deepcopy(get_openapi(title="Bichinho do cardline: a API das automações", version=VERSION, routes=keep,
                                    description=INTRO, tags=TAGS))
    doc["servers"] = [{"url": "https://cardline.com.br"}]
    doc.setdefault("components", {})["securitySchemes"] = {"token": {
        "type": "http", "scheme": "bearer", "description": "O token de acesso do escopo bichinho (Perfil → Tokens de acesso)."}}
    doc["security"] = [{"token": []}]
    schemas = doc["components"].setdefault("schemas", {})
    schemas["Error"] = {"type": "object", "properties": {"detail": {"type": "string", "description": "a frase para a pessoa"}}}
    schemas["Report"] = {"type": "object", "description": "Os números do boletim da hora (só os que a hora teve).",
                         "properties": {k: {"type": "string" if k in ("what", "place", "map", "label", "fighter") else "number",
                                            "description": v} for k, v in REPORT_FIELDS.items()}}
    schemas["ReunionContribution"] = {"type": "object", "properties": {
        "name": {"type": ["string", "null"], "description": "Nome do bichinho quando visível à conta que lê."},
        "mine": {"type": "boolean", "description": "A contribuição da conta que lê."},
        "damage": {"type": "number", "description": "A participação creditada nos três irmãos, em pontos (o dano, descontada a cura "
                   "deles, mais o que segurou e o que ajudou; antes de 21/12/2026, o dano e o apoio)."},
        "damage_share": {"type": "number", "minimum": 0, "maximum": 1, "description": "O mesmo que `share` (o nome antigo)."},
        "share": {"type": "number", "minimum": 0, "maximum": 1, "description": "A fração da participação do grupo: a parte da conta no prêmio."},
        "parts": {"type": ["object", "null"], "description": "O porquê de `share`, na mesma escala (as três somam `share`): `dano`, "
                  "`segurou` (o golpe que veio no bichinho enquanto ele era o alvo do irmão) e `ajudou` (o crédito do suporte). "
                  "Nulo nos registros de antes de 21/12/2026.",
                  "properties": {k: {"type": "number", "minimum": 0, "maximum": 1} for k in ("dano", "segurou", "ajudou")}},
        "held": {"type": "number", "description": "O que segurou, em vida (o tamanho do golpe que veio, antes da defesa). Ausente quando zero."},
        "support": {"type": "number", "description": "O crédito do suporte (a cura, a bolha, o ombro, a abertura). Ausente quando zero."},
        "taken": {"type": ["number", "null"], "description": "Vida perdida após a defesa. Nulo nos registros antigos."},
        "healed": {"type": ["number", "null"], "description": "Vida recuperada pelo próprio bichinho. Nulo nos registros antigos."},
        "combos": {"type": "integer", "description": "Combos realizados (nos registros antigos, apenas os combos creditados com dano)."},
        "falls": {"type": ["integer", "null"], "description": "Quedas nas rodadas fechadas. Nulo nos registros antigos."},
    }}
    schemas["DiaryEntry"] = {"type": "object", "properties": {
        "at": {"type": "string", "format": "date-time"}, "kind": {"type": "string", "description": "`report` é o boletim da hora"},
        "text": {"type": "string"}, "link": {"type": ["string", "null"]},
        "api": {"type": "boolean", "description": "gravada por uma ação do seu token"},
        "data": {"$ref": "#/components/schemas/Report"},
        "contributions": {"type": "array", "description": "Presente no relato da Reunião dos Filhos.",
                          "items": {"$ref": "#/components/schemas/ReunionContribution"}}}}
    schemas["PetScreen"] = {"type": "object", "additionalProperties": True,
                            "description": "A tela do bichinho (os campos mais usados; há outros).", "properties": {
        "mine": {"type": "boolean"}, "diary": {"type": "array", "items": {"$ref": "#/components/schemas/DiaryEntry"}},
        "pet": {"type": ["object", "null"], "additionalProperties": True, "properties": {
            k: {"description": v} for k, v in {
                "id": "o número do ativo", "name": "o nome", "level": "o nível", "place": "onde está", "needs": "as barras",
                "health_band": "a faixa da saúde", "stats": "as forças; em cada uma, `origin` divide o treino permanente em `born` (o nascimento), `level` (os níveis) e `invested` (o resto), e `tree_bonus` é o que a árvore soma em combate", "coins": "as moedas", "items": "a sacola",
                "talents": "a árvore e o que está oferecido", "gear": "o que veste", "goals": "os objetivos do dia, da semana e da vida",
                "places": "os lugares, abertos ou não, com a defesa de cada um; `horn`, se a Trombeta do Desafiante toca ali (a ação `trombeta`, com o ativo no lugar)",
                "horn_why": "para quem guarda a Trombeta do Desafiante, com o ativo num lugar em que ela toca: por que ela não toca agora (com a hora em que dá, quando é o chefão de evento), ou null se toca", "trips": "os destinos de expedição",
                "arena_board": "o placar da Arena do dia; `alert`, o aviso quando o morador escalado saiu da Arena sem o dono mandar voltar e os ciclos pararam (null sem alerta); `fighter`, quem luta pela conta; `night`, a Noite da Arena de agora ou a próxima (`starts_at`, `ends_at`, `live`, "
                               "`cycles`, `presence`; durante ela, `mine` com os pontos, os ciclos e a parte, e `fighting`; `last`, os campeões da "
                               "última com a contagem de cada um; `titles`, as vitórias da conta; `horns`, as Trombetas do Desafiante guardadas; `points`, durante ela, a soma dos pontos de todas as contas, e `legend_min`, a "
                               "soma que garante o lendário (abaixo, o item sorteado sai com as chances normais); `lineup`, a escalação: `open` "
                               "(desde `opens_at`, 48 h antes), `locked` (o escalado está preso na Arena), `pick` (quem a conta escalou: `pet`, "
                               "`name`, `role` ativo ou morador, `status` escalado, a_caminho, lutando, voltou ou nao_foi, `why` quando não "
                               "pôde ir, `from`, `back_to` e os rótulos, `at`, `went_at`, `back_at`) e `candidates` (o ativo e os moradores, "
                               "com `can`, `why_not` e `picked`)", "event": "o chefão de evento de agora", "asleep": "se está dormindo",
                "raising": "a criação (só para o dono): o mimo (`spoil`) e o respeito (`respect`), de 0 a 100; o jeito que saiu ou, "
                           "até o nível `at`, o que sairia hoje (`style`, `label`, `locked`) e o vizinho quando faltam poucos "
                           "pontos (`near`); os cortes (`wild`: o vínculo abaixo do qual sai Arisco; `gap`: a diferença que dá "
                           "Dengoso ou Disciplinado)"}.items()}},
        "result": {"description": "o que a ação fez (nas respostas das ações)"}}}
    act = schemas.get("PetAct")
    if act:
        act["properties"]["action"]["enum"] = sorted(ACTIONS)
        act["properties"]["action"]["description"] = "a ação; o `arg` de cada uma está em `x-actions`"
        act["x-actions"] = {k: {"grupo": g, "arg": a, "faz": t} for k, (g, a, t) in sorted(ACTIONS.items())}
    errors = {"400": "falta algo ou a regra não deixa", "401": "token inválido, vencido ou revogado",
              "403": "fora do escopo do token", "404": "não existe para você", "429": "o limite do dia acabou"}
    for path, ops in doc["paths"].items():
        for method, op in ops.items():
            tag, summary, when = GUIDE.get((method.upper(), path), ("Ler", op.get("summary", ""), ""))
            op.update(tags=[tag], summary=summary, description=(when + ("\n\n" + op["description"] if op.get("description") else "")).strip())
            resp = op.setdefault("responses", {})
            if (method.upper(), path) in SCREEN:
                for code in ("200", "201"):
                    if code in resp:
                        resp[code]["content"] = {"application/json": {"schema": {"$ref": "#/components/schemas/PetScreen"}}}
            for code, text in errors.items():
                resp.setdefault(code, {"description": text, "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Error"}}}})
    return doc
