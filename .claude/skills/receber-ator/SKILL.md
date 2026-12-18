---
name: receber-ator
description: Use ao trazer do Asset Factory sprites de bichinhos, monstros, chefes, poses, efeitos de poderes e sinais de combate para o CardLine.
---

Rode node scripts/qa_actor.mjs ../asset-factory/runs/ID. Abra sheet.png e preview.gif. Compare ao desenho aprovado e confira transparência, junções e pés nas duas direções. Use o guia de ator-modular na fábrica para corrigir a receita.

Mapeie as poses reais antes da troca. Consulte petart.POSES para cuidados e defesa (hurt corresponde a hit), PET_MON para monstros e petBossMoveDraw para chefes. Acrescente clipes específicos de sono, comida, guarda e fases quando se aplicarem. Mantenha o desenho anterior para poses ausentes. Nunca publique o caranguejo de teste como espécie do jogo.

Use sampleActor de scripts/actor.mjs para conferir a posição e o tempo por plano. Desenhe sem interpolação, com os pés na posição da simulação. Para uma magia, use launch no release, faça o projétil seguir o alvo até o impacto confirmado e separe os planos far, floor, ground e air. Com movimento reduzido, mantenha os avisos de área legíveis. O código de QA não é carregado pela página. Ao integrar um ator real, adapte a chamada no desenhista dele e confira no navegador em 320, 390 e 1200 px, dia e noite. O agente bichinho-arte revisa o visual. Qualquer regra nova passa antes por bichinho-design.

Para produzir um modelo compatível com petLayers, passe uma pasta nova como segundo argumento de qa_actor.mjs. O adaptador mantém as peças individuais e traduz a posição de cada uma para uma âncora por quadro. Ele expande ticks em quadros de 125 ms. O quadro release vira releaseFrame, usado para disparo. O impacto é um sinal separado. Antes de cadastrar o modelo, com o servidor de QA no ar, rode `uv run --with playwright python scripts/qa_actor.py PASTA_DO_QA ../asset-factory/runs/ID`. O navegador recebe o modelo temporário por interceptação local e confere os pontos de saída. O ensaio cobre o compositor dos bichinhos. Monstros e chefes têm desenhistas próprios e usam os planos e o relógio de sampleActor.
