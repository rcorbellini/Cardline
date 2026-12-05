"""Capturas de uma tela da página nas larguras e temas de conferir (docs/design.md), com o aviso de rolagem lateral.

Fala com o servidor de teste (qa_server.py, porta 8765) ou com a cópia local (qa_copia.py, porta 8766). Cada
captura sai em <saída>/<nome>-<largura>-<tema>.png. Os erros de JavaScript da página aparecem na saída, e "ROLA DE
LADO" marca a largura que alarga a página.

    uv run -q --with playwright python scripts/qa_shots.py "$SCRATCH/qa" "#/colecao?jogo=lorcana" --nome colecao
    uv run -q --with playwright python scripts/qa_shots.py "$SCRATCH/copia" "#/estatisticas" --tabelas --inteira
    uv run -q --with playwright python scripts/qa_shots.py "$SCRATCH/qa" "#/colecao/lacrados" \\
        --clicar "[data-sealed-open]" --rolar-ate "#sealed-chart" --nome selado

A pasta diz de onde vem a sessão: tokens.json (servidor de teste; `--conta friend` para a conta grátis) ou token
(cópia). As capturas se olham com a ferramenta de leitura de arquivos, que mostra PNG.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from pathlib import Path

from playwright.async_api import async_playwright

COOKIE = "cardline_sessao"


def session(root: Path, account: str) -> tuple[str, str]:
    """O cookie e o endereço: a cópia (pasta com `token`) ou o servidor de teste (`tokens.json`)."""
    if (root / "token").exists():
        return (root / "token").read_text().strip(), f"http://127.0.0.1:{os.environ.get('CARDLINE_COPIA_PORT', '8766')}"  # outra sessão pode ocupar a 8766: suba a cópia com --port
    port = os.environ.get("CARDLINE_QA_PORT", "8765")  # outra sessão pode ocupar a 8765: suba o servidor com --port e exporte esta
    return json.loads((root / "tokens.json").read_text())[account], f"http://127.0.0.1:{port}"


async def shoot(a) -> None:
    token, url = session(a.root, a.conta)
    out = a.saida or a.root / "shots"
    out.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(channel="chrome", headless=True)
        for width in a.larguras:
            for theme in a.temas:
                ctx = await browser.new_context(viewport={"width": width, "height": a.altura}, device_scale_factor=2,
                                                color_scheme="dark" if theme == "escuro" else "light")
                if token:
                    await ctx.add_cookies([{"name": COOKIE, "value": token, "url": url}])
                page = await ctx.new_page()
                page.on("pageerror", lambda e, w=width: print(f"  erro de JavaScript ({w}px): {e}"))
                page.on("dialog", lambda d: asyncio.ensure_future(d.accept()))
                path = a.rota if a.rota.startswith("/") else "/" + a.rota
                await page.goto(url + path)
                await page.wait_for_timeout(a.espera)
                if a.tabelas:
                    await page.evaluate("document.querySelectorAll('details').forEach(d => d.open = true)")
                if a.clicar:
                    await page.click(a.clicar)
                    await page.wait_for_timeout(1200)
                if a.rolar_ate:
                    await page.locator(a.rolar_ate).first.scroll_into_view_if_needed()
                await page.wait_for_timeout(400)
                wide = await page.evaluate("document.documentElement.scrollWidth > innerWidth")
                file = out / f"{a.nome}-{width}-{theme}.png"
                await page.screenshot(path=str(file), full_page=a.inteira)
                print(f"{file}{'  ROLA DE LADO' if wide else ''}")
                await ctx.close()
        await browser.close()


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("root", type=Path, help="pasta do servidor de teste ou da cópia")
    p.add_argument("rota", help='o endereço depois do servidor, ex.: "#/colecao?jogo=lorcana" ou "/@dono#/colecao"')
    p.add_argument("--nome", default="tela", help="começo do nome dos arquivos")
    p.add_argument("--saida", type=Path, help="pasta das capturas (padrão: <pasta>/shots)")
    p.add_argument("--larguras", type=lambda s: [int(x) for x in s.split(",")], default=[390, 320, 1200])
    p.add_argument("--temas", type=lambda s: s.split(","), default=["escuro", "claro"])
    p.add_argument("--altura", type=int, default=900)
    p.add_argument("--conta", default="boss", help="no servidor de teste: boss (@dono) ou friend (@amiga)")
    p.add_argument("--clicar", help="seletor para clicar antes da captura (abre um diálogo, um menu)")
    p.add_argument("--rolar-ate", help="seletor para rolar até ele (dentro de um diálogo também)")
    p.add_argument("--tabelas", action="store_true", help='abre os <details> ("Ver tabela")')
    p.add_argument("--inteira", action="store_true", help="a página inteira, não só a tela")
    p.add_argument("--espera", type=int, default=2000, help="ms para a página carregar")
    asyncio.run(shoot(p.parse_args()))


if __name__ == "__main__":
    main()
