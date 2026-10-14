---
name: layout
description: Use ao mexer no visual da página do cardline (cardline/web: app.css, glass.css, index.html ou o HTML que o app.js monta), seja tela nova, botão, formulário, lista, detalhe, gráfico, tabela ou imagem. Traz as regras do estilo vidro líquido, as armadilhas que já quebraram o layout e a conferência no navegador.
---

# Mexer no layout do cardline sem quebrar o vidro líquido

1. **Leia `docs/design.md` antes de escrever CSS ou HTML:** os princípios e a seção do componente que vai mudar. Ele
   registra o que o dono já decidiu e o porquê, por exemplo:
   - a cor do destaque só na ação principal;
   - opção marcada sem cor;
   - campos sem lente;
   - nada de vidro sobre vidro;
   - legenda curta;
   - tabelas que viram lista no celular;
   - fotos sem moldura branca.
2. **Reaproveite os padrões que já existem** antes de criar um novo:
   - `.btn`, `.btn.ghost`, `.linkbtn`;
   - `kv()` e `kvHead()` nos detalhes;
   - `timeChart()` e `areaUnder()` nos gráficos;
   - `class="stack"` nas tabelas largas;
   - `sealedImg()` nas fotos de lacrado;
   - o `glide()` nos seletores (vem só com `aria-pressed` ou `aria-current`).

   As convenções do código estão em `cardline/web/CLAUDE.md`.
3. **Confira no navegador** (o servidor de teste está em `docs/qa.md`):

   ```bash
   uv run python scripts/qa_server.py "$SCRATCH/qa" --cartas 10,pkm-sv03.5 > "$SCRATCH/qa.log" 2>&1 &
   uv run -q --with playwright python scripts/qa_shots.py "$SCRATCH/qa" "#/colecao?jogo=lorcana" --nome colecao
   ```

   - O padrão são 390 e 320 px e 1200 px, nos temas escuro e claro. "ROLA DE LADO" na saída é defeito. Olhe as
     capturas com a ferramenta de leitura.
   - Listas, Estatísticas, redes e negociações precisam de volume real. Use a cópia local (`scripts/qa_copia.py`),
     só para olhar, e apague a pasta no fim.
   - Se a tela também aparece no perfil de outra pessoa, confira com `--conta friend` e a rota `/@dono#/...`.
4. **Faça o checklist do fim do `docs/design.md`.** Se a mudança cria um padrão novo, corrige uma armadilha ou vem de
   uma pesquisa nova (cite a fonte), atualize o `docs/design.md` no mesmo commit. É isso que impede a próxima sessão
   de desfazer o trabalho.
5. **Na resposta, diga o que a captura não mostra** (o toque no celular, o `hover`) e peça ao dono para conferir no
   aparelho.
