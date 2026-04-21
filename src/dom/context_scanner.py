import json
import os
from pathlib import Path
from typing import Dict, List
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

from src.utils.fs import write_text

def load_json(path: str) -> Dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))

def _login_values(auth_cfg: Dict) -> Dict:
    load_dotenv()
    return {
        "username": os.getenv(auth_cfg.get("username_env", "DOM_USERNAME"), ""),
        "password": os.getenv(auth_cfg.get("password_env", "DOM_PASSWORD"), ""),
    }

def _infer_login_selectors(page) -> Dict:
    js = r"""
() => {
  function pick(selectors) {
    for (const sel of selectors) {
      const el = document.querySelector(sel);
      if (el) return sel;
    }
    return '';
  }
  return {
    username_selector: pick([
      'input[type="email"]',
      'input[type="text"]',
      'input[name*="user" i]',
      'input[id*="user" i]',
      'input[name*="email" i]',
      'input[id*="email" i]'
    ]),
    password_selector: pick([
      'input[type="password"]',
      'input[name*="pass" i]',
      'input[id*="pass" i]'
    ]),
    submit_selector: pick([
      'button[type="submit"]',
      'input[type="submit"]',
      'button',
      '[role="button"]'
    ])
  };
}
"""
    return page.evaluate(js)

def perform_login(page, auth_cfg: Dict) -> Dict:
    selectors = {
        "username_selector": auth_cfg.get("username_selector", ""),
        "password_selector": auth_cfg.get("password_selector", ""),
        "submit_selector": auth_cfg.get("submit_selector", ""),
    }
    if not selectors["username_selector"] or not selectors["password_selector"]:
        inferred = _infer_login_selectors(page)
        for k, v in inferred.items():
            if v and not selectors.get(k):
                selectors[k] = v

    creds = _login_values(auth_cfg)
    if selectors["username_selector"] and creds["username"]:
        page.locator(selectors["username_selector"]).first.fill(creds["username"])
    if selectors["password_selector"] and creds["password"]:
        page.locator(selectors["password_selector"]).first.fill(creds["password"])

    if selectors["submit_selector"]:
        try:
            page.locator(selectors["submit_selector"]).first.click(timeout=10000)
        except Exception:
            pass
    elif selectors["password_selector"]:
        try:
            page.locator(selectors["password_selector"]).first.press("Enter")
        except Exception:
            pass

    wait_for_url = auth_cfg.get("post_login_wait_for_url")
    if wait_for_url:
        try:
            page.wait_for_url(wait_for_url, timeout=30000)
        except PlaywrightTimeoutError:
            pass
    page.wait_for_timeout(int(auth_cfg.get("extra_wait_ms", 1000)))
    return selectors

def save_auth_state(base_url: str, auth_config_path: str = "", state_file: str = ".playwright/auth.json") -> Dict:
    auth_cfg = load_json(auth_config_path) if auth_config_path and Path(auth_config_path).exists() else {}
    state_path = Path(state_file)
    state_path.parent.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(auth_cfg.get("login_url", base_url) or base_url, wait_until="domcontentloaded", timeout=60000)
        selectors = perform_login(page, auth_cfg)
        page.context.storage_state(path=str(state_path))
        browser.close()

    return {"state_file": str(state_path), "used_selectors": selectors}

def _collect_elements(page) -> List[Dict]:
    js = r"""
() => {
  function attrs(el) {
    const out = {};
    for (const a of Array.from(el.attributes || [])) out[a.name] = a.value;
    return out;
  }
  function norm(s) {
    return (s || '').replace(/\s+/g, ' ').trim();
  }
  const nodes = Array.from(document.querySelectorAll(
    'input, textarea, select, button, a, label, [role], [data-testid], [data-test], [data-qa], [data-cy]'
  ));
  return nodes.map((el, idx) => ({
    index: idx,
    tag: (el.tagName || '').toLowerCase(),
    type: el.getAttribute('type') || '',
    role: el.getAttribute('role') || '',
    id: el.id || '',
    name: el.getAttribute('name') || '',
    placeholder: el.getAttribute('placeholder') || '',
    ariaLabel: el.getAttribute('aria-label') || '',
    text: norm(el.innerText || el.textContent || ''),
    attrs: attrs(el)
  }));
}
"""
    return page.evaluate(js)

def scan_contexts(base_url: str, auth_config_path: str = "", routes_path: str = "", state_file: str = "", save_to: str = "") -> Dict:
    auth_cfg = load_json(auth_config_path) if auth_config_path and Path(auth_config_path).exists() else {}
    routes_cfg = load_json(routes_path) if routes_path and Path(routes_path).exists() else {"routes": [{"name": "home", "url": base_url}]}
    routes = routes_cfg.get("routes", [])
    inventory = {"base_url": base_url, "pages": []}

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(storage_state=state_file) if state_file and Path(state_file).exists() else browser.new_context()
        page = context.new_page()

        first_url = auth_cfg.get("login_url", base_url) or base_url
        page.goto(first_url, wait_until="domcontentloaded", timeout=60000)

        creds = _login_values(auth_cfg)
        should_login = not (state_file and Path(state_file).exists()) and bool(creds["username"] and creds["password"])
        if should_login:
            perform_login(page, auth_cfg)

        for route in routes:
            name = route.get("name", "page")
            url = route.get("url", base_url)
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(int(route.get("wait_ms", 800)))
            except PlaywrightTimeoutError:
                pass

            inventory["pages"].append({
                "name": name,
                "url": page.url,
                "keywords": route.get("keywords", []),
                "elements": _collect_elements(page),
            })

        context.close()
        browser.close()

    if save_to:
        write_text(save_to, json.dumps(inventory, indent=2))
    return inventory
