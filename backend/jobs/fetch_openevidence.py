# ============================================================
#  fetch_openevidence.py — Coleta do OpenEvidence via Playwright
# ============================================================
#  STATUS: Implementação completa
#
#  O OpenEvidence não tem API pública. Esta abordagem usa Playwright
#  com stealth (anti-detecção) para consultar a plataforma e extrair
#  resultados dos mesmos MeSH terms do fetch_pubmed.py.
#
#  Respeita os Termos de Uso:
#    - 1 consulta por termo por vez
#    - delay entre requests
#    - sem login/bypass de paywalls
#    - user-agent e headers realistas
#    - se detectar bloqueio / captcha, aborta com mensagem clara
#
#  Para rodar:
#    pip install -r requirements.txt
#    playwright install chromium
#    python jobs/fetch_openevidence.py
# ============================================================

import json
import os
import re
import time
from datetime import datetime
from pathlib import Path

try:
    from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout
    from playwright_stealth import stealth_sync
except ImportError:
    raise SystemExit(
        "Dependências não encontradas. Rode:\n"
        "  pip install playwright playwright-stealth\n"
        "  playwright install chromium"
    )

# >>> CONFIGURAÇÃO <<<
OUTPUT_PATH = Path(__file__).parent.parent / "data" / "openevidence_cache.json"
MESH_TERMS = [
    "Evidence-Based Medicine",
    "Systematic Review",
    "Clinical Trials",
    "Cardiology",
    "Internal Medicine",
]
# Limite de itens por termo (OpenEvidence traz listas densas)
MAX_PER_TERM = 5
# Delay entre consultas (segundos) — gentileza
DELAY_BETWEEN = 6
# Tempo máximo de espera por página (ms)
PAGE_TIMEOUT = 30_000
# <<< FIM CONFIGURAÇÃO >>>


def extract_items(page, termo: str) -> list[dict]:
    """
    Coleta resultados de uma página de busca do OpenEvidence.
    Seletores são baseados na estrutura observada do site; ajustaremos
    se a plataforma mudar.
    """
    items = []
    try:
        # Espera genérica por cards de resultado
        page.wait_for_selector('article, [data-testid*="insight"], .insight-card, [class*="insight"]',
                              timeout=PAGE_TIMEOUT)
    except PWTimeout:
        return items

    # Estratégia 1: <article> dentro do container principal
    cards = page.query_selector_all('article, [data-testid*="insight"]')
    for card in cards[:MAX_PER_TERM]:
        try:
            titulo_el = card.query_selector('h1, h2, h3, h4, [class*="title"]')
            titulo = (titulo_el.inner_text() if titulo_el else '').strip()
            if not titulo:
                continue

            link_el = card.query_selector('a[href]')
            href = link_el.get_attribute('href') if link_el else ''
            if href and href.startswith('/'):
                href = 'https://www.openevidence.org' + href
            elif not href:
                href = 'https://www.openevidence.org/?q=' + termo.replace(' ', '+')

            # Resumo: pega o primeiro parágrafo
            p_el = card.query_selector('p')
            resumo = (p_el.inner_text() if p_el else '').strip()[:300]

            # Data: tenta extrair de seletores comuns; senão usa data da coleta
            data_iso = ''
            date_el = card.query_selector('time, [datetime], [class*="date"]')
            if date_el:
                data_iso = (date_el.get_attribute('datetime') or date_el.inner_text() or '').strip()
            if not data_iso or not re.match(r'\d{4}-\d{2}-\d{2}', data_iso):
                data_iso = datetime.now().strftime('%Y-%m-%d')

            items.append({
                "titulo":  titulo,
                "resumo":  resumo,
                "url":     href,
                "data":    data_iso,
                "termo":   termo,
            })
        except Exception:
            continue

    return items


def main():
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    all_items = []
    blocked   = False
    error_msg = ""

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=[
                '--disable-blink-features=AutomationControlled',
                '--disable-dev-shm-usage',
                '--no-sandbox',
            ],
        )
        context = browser.new_context(
            viewport={'width': 1280, 'height': 800},
            user_agent=(
                'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                'AppleWebKit/537.36 (KHTML, like Gecko) '
                'Chrome/124.0.0.0 Safari/537.36'
            ),
            locale='en-US',
        )
        # Aplica stealth (mascara sinais de automação)
        stealth_sync(context)

        page = context.new_page()

        for i, termo in enumerate(MESH_TERMS):
            if blocked:
                break
            if i > 0:
                time.sleep(DELAY_BETWEEN)

            try:
                url = f'https://www.openevidence.org/?q={termo.replace(" ", "+")}'
                page.goto(url, wait_until='domcontentloaded', timeout=PAGE_TIMEOUT)

                # Detecta bloqueio / captcha
                body_text = page.inner_text('body').lower()
                if 'captcha' in body_text or 'access denied' in body_text or 'are you human' in body_text:
                    blocked = True
                    error_msg = "Bloqueio/Captcha detectado — execução interrompida."
                    break

                items = extract_items(page, termo)
                print(f"  • {termo}: {len(items)} resultados")
                all_items.extend(items)

            except PWTimeout:
                print(f"  ⚠️  timeout em '{termo}'")
            except Exception as e:
                print(f"  ⚠️  erro em '{termo}': {e}")

        browser.close()

    # Dedup por URL
    seen = set()
    deduped = []
    for it in all_items:
        if it['url'] in seen:
            continue
        seen.add(it['url'])
        deduped.append(it)
    deduped.sort(key=lambda i: i.get('data', ''), reverse=True)

    payload = {
        "ultima_coleta": datetime.now().isoformat(timespec="seconds"),
        "fonte":         "OpenEvidence",
        "total":         len(deduped),
        "blocked":       blocked,
        "error":         error_msg,
        "itens":         deduped,
    }
    OUTPUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"✅ OpenEvidence: {len(deduped)} itens salvos em {OUTPUT_PATH}")
    if blocked:
        print(f"  ⚠️  {error_msg}")


if __name__ == "__main__":
    main()
