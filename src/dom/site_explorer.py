import json
from pathlib import Path
from typing import Dict, List
from urllib.parse import urljoin, urlparse
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
from src.utils.text import route_name_from_url

def _same_origin(base_url: str, target_url: str) -> bool:
    a = urlparse(base_url)
    b = urlparse(target_url)
    return (a.scheme, a.netloc) == (b.scheme, b.netloc)

def discover_routes(base_url: str, state_file: str = "", max_routes: int = 8, save_to: str = "") -> Dict:
    candidates: List[Dict] = [{"url": base_url, "name": route_name_from_url(base_url), "keywords": []}]
    seen = {base_url}

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(storage_state=state_file) if state_file and Path(state_file).exists() else browser.new_context()
        page = context.new_page()
        page.goto(base_url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(1200)

        js = r"""
() => {
  const links = Array.from(document.querySelectorAll('a[href]'));
  return links.map(a => ({
    href: a.getAttribute('href') || '',
    text: (a.innerText || a.textContent || '').replace(/\s+/g, ' ').trim()
  }));
}
"""
        try:
            raw_links = page.evaluate(js)
        except PlaywrightTimeoutError:
            raw_links = []

        for item in raw_links:
            href = item.get("href", "")
            if not href or href.startswith("#") or href.lower().startswith("javascript:"):
                continue
            full = urljoin(base_url, href)
            if not _same_origin(base_url, full):
                continue
            if full in seen:
                continue
            seen.add(full)
            candidates.append({
                "url": full,
                "name": route_name_from_url(full),
                "keywords": [item.get("text", "")] if item.get("text") else []
            })
            if len(candidates) >= max_routes:
                break

        context.close()
        browser.close()

    payload = {"routes": candidates}
    if save_to:
        Path(save_to).write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload
