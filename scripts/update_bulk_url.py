#!/usr/bin/env python3
"""
Script de automação para atualizar a "Nova URL" na página
http://127.0.0.1:8000/admin/links/bulk-update

Uso:
  pip install -r requirements.txt
  playwright install
  python scripts/update_bulk_url.py

O script pergunta pela URL, abre o navegador e tenta efetuar login
com as credenciais fornecidas e atualizar o campo "Nova URL".
"""
from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout
import time
import argparse
import sys

URL_LOGIN = "http://127.0.0.1:8000/admin/links/bulk-update"
USERNAME = "RafaelPinho"
PASSWORD = "@21314100"

def main():
    parser = argparse.ArgumentParser(description="Atualiza 'Nova URL' via interface administrativa.")
    parser.add_argument("--url", "-u", help="URL a ser inserida (opcional). se ausente, pede no prompt).")
    args = parser.parse_args()
    nova_url = args.url
    if not nova_url:
        # se rodando sem TTY (py -3w) não podemos usar input; garantir fallback
        try:
            nova_url = input("Cole a URL a ser inserida e pressione Enter: ").strip()
        except Exception:
            print("Nenhuma URL fornecida e entrada não disponível. Abortando.")
            return
    if not nova_url:
        print("URL vazia — abortando.")
        return
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()
        page.goto(URL_LOGIN)
        try_login(page)
        # depois do login, garantir que estamos na página de bulk-update
        try:
            page.goto(URL_LOGIN)
        except Exception:
            pass
        page.wait_for_load_state("networkidle")
        time.sleep(1)

        found = False
        try:
            row = page.locator('xpath=//tr[.//text()[contains(., "GESTÃO DE IMAGENS")]]').first
            if row.count() > 0:
                try:
                    row.locator('text=Editar').click(timeout=3000)
                    found = True
                except Exception:
                    try:
                        row.locator('text=Edit').click(timeout=3000)
                        found = True
                    except Exception:
                        row.locator('a').first.click()
                        found = True
        except Exception:
            pass

        if not found:
            try:
                page.locator('text=GESTÃO DE IMAGENS').first.click()
                found = True
            except Exception:
                pass

        if not found:
            print("Não encontrei 'GESTÃO DE IMAGENS' — verifique a página.")
            browser.close()
            return

        page.wait_for_load_state("networkidle")
        time.sleep(1)

        filled = False
        try:
            page.get_by_label("Nova URL").fill(nova_url, timeout=3000)
            filled = True
        except Exception:
            pass

        if not filled:
            try:
                page.locator('input[placeholder="Nova URL"]').fill(nova_url, timeout=3000)
                filled = True
            except Exception:
                pass

        if not filled:
            try:
                inp = page.locator('xpath=//label[contains(., "Nova URL")]/following::input[1]')
                if inp.count() > 0:
                    inp.first.fill(nova_url)
                    filled = True
            except Exception:
                pass

        if not filled:
            candidates = page.locator('input')
            for i in range(min(10, candidates.count())):
                handle = candidates.nth(i)
                try:
                    nm = handle.get_attribute("name") or ""
                    idv = handle.get_attribute("id") or ""
                    if "url" in nm.lower() or "url" in idv.lower():
                        handle.fill(nova_url)
                        filled = True
                        break
                except Exception:
                    continue

        if not filled:
            print("Não consegui localizar o campo 'Nova URL'.")
            browser.close()
            return

        clicked_save = False
        for txt in ("Salvar", "Save", "Gravar"):
            try:
                page.locator(f'text="{txt}"').first.click(timeout=3000)
                clicked_save = True
                break
            except Exception:
                pass

        if not clicked_save:
            try:
                page.locator('input[type="submit"]').first.click()
                clicked_save = True
            except Exception:
                pass

        if clicked_save:
            print("Ação realizada — verifique no navegador se a URL foi salva.")
        else:
            print("Não encontrei botão de salvar; verifique manualmente.")

        time.sleep(2)
        browser.close()

def try_login(page):
    selectors_username = [
        'input#id_username',
        'input[name="username"]',
        'input[name="login"]',
        'input[type="text"][name]'
    ]
    selectors_password = [
        'input#id_password',
        'input[name="password"]',
        'input[type="password"]'
    ]

    try:
        # espere um campo de senha aparecer — sinal de que estamos na página de login
        page.wait_for_selector(','.join(selectors_password), timeout=4000)
    except Exception:
        return

    user = None
    for s in selectors_username:
        try:
            el = page.query_selector(s)
            if el:
                user = el
                break
        except Exception:
            continue

    if not user:
        try:
            user = page.query_selector('input[type="text"]')
        except Exception:
            user = None

    pwd = None
    for s in selectors_password:
        try:
            el = page.query_selector(s)
            if el:
                pwd = el
                break
        except Exception:
            continue

    try:
        if user:
            try:
                user.fill(USERNAME)
            except Exception:
                pass
        if pwd:
            try:
                pwd.fill(PASSWORD)
            except Exception:
                pass

        # Submeter o formulário: tente Enter na senha, botão submit ou botões comuns
        submitted = False
        try:
            if pwd:
                pwd.press("Enter")
                submitted = True
        except Exception:
            submitted = False

        if not submitted:
            try:
                if page.query_selector('input[type="submit"]'):
                    page.click('input[type="submit"]')
                    submitted = True
            except Exception:
                submitted = False

        if not submitted:
            for txt in ('text="Log in"', 'text="Login"', 'text="Entrar"', 'text="Sign in"', 'text="Acessar"'):
                try:
                    page.locator(txt).first.click()
                    submitted = True
                    break
                except Exception:
                    continue

        try:
            page.wait_for_load_state("networkidle", timeout=5000)
        except Exception:
            pass
    except Exception:
        pass


def run_with_url(nova_url: str):
    """Run the automation using the given URL. Exposed for GUI use."""
    if not nova_url:
        raise ValueError("nova_url is required")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()
        page.goto(URL_LOGIN)
        try_login(page)
        try:
            page.goto(URL_LOGIN)
        except Exception:
            pass
        page.wait_for_load_state("networkidle")
        time.sleep(1)

        found = False
        try:
            row = page.locator('xpath=//tr[.//text()[contains(., "GESTÃO DE IMAGENS")]]').first
            if row.count() > 0:
                try:
                    row.locator('text=Editar').click(timeout=3000)
                    found = True
                except Exception:
                    try:
                        row.locator('text=Edit').click(timeout=3000)
                        found = True
                    except Exception:
                        row.locator('a').first.click()
                        found = True
        except Exception:
            pass

        if not found:
            try:
                page.locator('text=GESTÃO DE IMAGENS').first.click()
                found = True
            except Exception:
                pass

        if not found:
            browser.close()
            raise RuntimeError("Não encontrei 'GESTÃO DE IMAGENS' — verifique a página.")

        page.wait_for_load_state("networkidle")
        time.sleep(1)

        filled = False
        try:
            page.get_by_label("Nova URL").fill(nova_url, timeout=3000)
            filled = True
        except Exception:
            pass

        if not filled:
            try:
                page.locator('input[placeholder="Nova URL"]').fill(nova_url, timeout=3000)
                filled = True
            except Exception:
                pass

        if not filled:
            try:
                inp = page.locator('xpath=//label[contains(., "Nova URL")]/following::input[1]')
                if inp.count() > 0:
                    inp.first.fill(nova_url)
                    filled = True
            except Exception:
                pass

        if not filled:
            candidates = page.locator('input')
            for i in range(min(10, candidates.count())):
                handle = candidates.nth(i)
                try:
                    nm = handle.get_attribute("name") or ""
                    idv = handle.get_attribute("id") or ""
                    if "url" in nm.lower() or "url" in idv.lower():
                        handle.fill(nova_url)
                        filled = True
                        break
                except Exception:
                    continue

        if not filled:
            browser.close()
            raise RuntimeError("Não consegui localizar o campo 'Nova URL'.")

        clicked_save = False
        for txt in ("Salvar", "Save", "Gravar"):
            try:
                page.locator(f'text="{txt}"').first.click(timeout=3000)
                clicked_save = True
                break
            except Exception:
                pass

        if not clicked_save:
            try:
                page.locator('input[type="submit"]').first.click()
                clicked_save = True
            except Exception:
                pass

        time.sleep(2)
        browser.close()
        return clicked_save

if __name__ == "__main__":
    main()
