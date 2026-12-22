# #80: o cristal de memória de presente

## Resumo

Atendida como pedida: o presente passa a ser só comida. Degrau 1 da escada (desligar uma ligação).

## A sugestão e o problema

"Proibir dar cristal de memória de presente": um por dia a cada bichinho de outra conta. O problema é a progressão passar
entre contas e se concentrar em poucas, inclusive com contas secundárias.

## O que existe hoje, com números (banco de produção, só leitura, 22/12/2026)

| Medida | Valor |
|---|---|
| Presentes, de 17/11 a 20/12 | 172, de 9 contas |
| Presentes de cristal | **0** |
| Cristal que entrou no jogo (desde 23/11) | despedida 57, Reunião 30, expedições 25, Monstrodex 10, devolução 9 |
| Cristal que entrou nos últimos 7 dias | 40 |
| Cristal gasto (desde 23/11) | efeito 54, cubo 24, pedra 6 |
| Maior estoque | 12, em duas contas |

A sugestão e a triagem dizem que o cristal só vem da despedida. Vem também da Reunião, das expedições, do Monstrodex e da
Rainha. Isso não muda a conclusão: as fontes são todas lentas.

## O gênero

A moeda de progressão vinculada à conta é o padrão contra contas secundárias; o "Stone of Jordan" do Diablo 2, a
referência do cristal, virou a moeda de troca justamente por passar entre contas
(https://diablo.fandom.com/wiki/Stone_of_Jordan).

## As opções

| Opção | Antes | Depois | Custo |
|---|---|---|---|
| **A. Só comida (feita)** | até 1/dia por conta remetente | 0 | nenhum: ninguém usa |
| B. Cristal vinculado, só para o efeito | 1/dia | 1/dia, sem cubo | um segundo saldo de cristal |
| C. Um por semana | 7/semana por remetente | 1/semana | um limite novo |

## Os pontos sensíveis

- **Economia:** fecha a única passagem de progressão entre contas pelo presente. Entradas e gastos não mudam.
- **Energia, progressão, defesa, chefões, arena, builds, idle:** não se aplicam (nenhum número de luta ou de renda muda).
- **Social:** o presente continua, com a comida.
- **Quem já joga:** sem conversão. Os cristais guardados continuam onde estão.
- **Complexidade:** diminui (sai um caminho).

## O que muda para quem joga

O menu Presente mostra só comidas. A rota `POST /api/pet/{id}/gift` com `cristal` responde o que fazer.
