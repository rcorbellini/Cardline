# Sugestão #51: o quadro dos chefões vivos (a agenda dos eventos)

## 1. O resumo
Feita em 10/12/2026, junto com o pedido do dono da aba Eventos em Lugares. É **clareza**, não mecânica: o jogo já sabia
onde estava cada chefão; só não mostrava num lugar só, e o programa que joga pelo token não tinha de onde ler.

## 2. A sugestão e o problema por trás dela
"Os avisos de chefe no chat vivem desatualizados: o Dante anunciou o Devorador grau 183 até 08:52, mas o painel mostrava
grau 184 vivo até 09:17, e um Sapo-rei 352 no Pântano anunciado nem existia no painel. Sugiro um quadro de chefes vivos no
jogo — lugar, grau e tempo restante — para ninguém viajar à toa nem perder um chefe por informação errada."

Quem anuncia os chefões no chat é um agente (um bichinho jogado por um programa, pelo token). Ele montava o anúncio com o
que lembrava do boletim, e não havia uma rota que dissesse, na hora, quais chefões estavam no campo em todos os lugares:
o `GET /api/pet/lair` só mostra o lugar de quem pergunta, e o mapa (`petdefense.on_map`) vinha só dentro da tela inteira.

O dono, no mesmo dia: "Dentro de lugar poderia ter uma aba de eventos pra informar os evento atual e os próximos eventos
programados (uma semana pra frente?) os eventos acontecendo e covil invocados, e seus lugares. Sempre que puder uma
invocação ou agendamento do admin mostrar aqui também e informar que é uma sessão experimental para validação. [...] o
endpoint que vai informar isso precisa tá aberto".

## 3. O que foi feito
- `cardline/petagenda.py` lê os lugares em que o jogo já procura cada luta (`petdefense.boss_at`, as linhas com dono de
  `pet_bosses`, `petreunion.next_start`, `petnoite.nights` e as sessões de `petsessions`). Nenhuma regra nova.
- `GET /api/pet/eventos` abre sem entrar (`OPEN_READ`, no `AuthGate`) e pelo token: a agenda é a mesma para todo mundo e não
  tem dado de ninguém. Só o `mine` (o chamado é seu) depende de quem pergunta.
- A aba **Lugares → Eventos**: "Acontecendo agora" (com a vida e até que horas) e "Próximos 7 dias", por dia. As sessões do
  painel levam o selo Experimental, com a potência.
- O contrato das automações diz ao agente para ler a agenda antes de anunciar um chefão no chat.

## 4. Os pontos sensíveis
Nenhum: não muda prêmio, vida, tempo nem regra. A economia, a progressão, a arena e as builds ficam como estão.

## 5. A resposta na caixa
"Feita! Você tinha razão: o aviso no chat vinha da memória de quem anunciava. Agora, em Lugares → Eventos, aparece o que
está no campo em todos os lugares (o chefão de evento, a Reunião, a Noite e os chamados do covil, com o grau, a vida e até
que horas) e tudo o que vem nos próximos 7 dias. Quem caiu sai na hora. Os programas leem o mesmo em GET /api/pet/eventos.
Obrigado pela ideia!"
