import json
from pathlib import Path
from typing import Dict, List

from src.dom.locator_resolver import load_inventory, resolve_hint_from_inventory
from src.planning.flow_parser import parse_scenarios_from_file, canonicalize_step
from src.po.reuse_index import load_pageobject_index, find_reusable_method
from src.po.js_class_patcher import patch_pageobject_file, create_pageobject_file
from src.utils.fs import ensure_dir, write_text
from src.utils.text import class_name_from_route, locator_key_from_hint, value_key_from_hint, to_js_identifier

def _method_name(action: str, hint: str) -> str:
    base = to_js_identifier(hint)
    prefix = {
        "open_page": "open",
        "login": "login",
        "click": "click",
        "fill": "fill",
        "select": "select",
        "upload": "upload",
        "verify": "verify",
        "switch_popup": "switchPopup",
        "switch_frame": "switchFrame",
    }.get(action, "perform")
    if base.lower().startswith(prefix.lower()):
        return base
    return prefix + (base[:1].upper() + base[1:] if base else "Step")

def _build_method(action: str, method_name: str, locator_key: str, canon: Dict) -> str:
    args = canon.get("args", [])
    if action == "open_page":
        return """  async open(url) {
    await this.page.goto(url);
  }"""
    if action == "login":
        return """  async login(username, password) {
    await this.locator('usernameInput').fill(username);
    await this.locator('passwordInput').fill(password);
    await this.locator('submitButton').click();
  }"""
    if action == "fill":
        return f"""  async {method_name}(value) {{
    await this.locator('{locator_key}').fill(value);
  }}"""
    if action == "select":
        return f"""  async {method_name}(value) {{
    await this.locator('{locator_key}').selectOption(value);
  }}"""
    if action == "upload":
        return f"""  async {method_name}(filePath) {{
    await this.locator('{locator_key}').setInputFiles(filePath);
  }}"""
    if action == "verify":
        return f"""  async {method_name}() {{
    await this.locator('{locator_key}').waitFor();
  }}"""
    if action == "switch_popup":
        return f"""  async {method_name}() {{
    const popupPromise = this.page.waitForEvent('popup');
    await this.locator('{locator_key}').click();
    return await popupPromise;
  }}"""
    if action == "switch_frame":
        return f"""  async {method_name}() {{
    return this.page.frameLocator({json.dumps(canon.get('hint', 'iframe'))});
  }}"""
    return f"""  async {method_name}() {{
    await this.locator('{locator_key}').click();
  }}"""

def _ensure_login_specs(specs: Dict, inventory: Dict):
    mapping = [
        ("username input", "usernameInput"),
        ("password input", "passwordInput"),
        ("submit button", "submitButton"),
    ]
    for hint, key in mapping:
        if key in specs:
            continue
        resolved = resolve_hint_from_inventory(inventory, hint, None)
        if resolved.get("best_spec"):
            specs[key] = resolved["best_spec"]

def complete_pageobjects(framework_root: str, testcase_file: str, dom_inventory_path: str, output_dir: str) -> Dict:
    inventory = load_inventory(dom_inventory_path)
    scenarios = parse_scenarios_from_file(testcase_file)

    source_po_root = Path(framework_root) / "pageObjects"
    patched_root = Path(output_dir) / "patched_framework" / "pageObjects"
    ensure_dir(str(patched_root))

    source_pos = load_pageobject_index(str(source_po_root))
    source_by_class = {po["class"]: po for po in source_pos}

    method_registry = {"scenarios": [], "unmapped_steps": []}
    patches: Dict[str, Dict] = {}

    for scenario in scenarios:
        step_results = []
        # load existing+future patched for reuse matching progressively
        for step in scenario["steps"]:
            canon = canonicalize_step(step["normalized"])
            action = canon["action"]

            if action == "unmapped":
                item = {"step_id": step["id"], "raw": step["raw"], "mapped": False, "reason": "No canonical action matched"}
                step_results.append(item)
                method_registry["unmapped_steps"].append(item)
                continue

            reusable = find_reusable_method(
                load_pageobject_index(str(source_po_root), str(patched_root)),
                action,
                canon["hint"],
                canon.get("method_hint", "")
            )
            if reusable:
                step_results.append({
                    "step_id": step["id"],
                    "raw": step["raw"],
                    "mapped": True,
                    "type": "method",
                    "pageObjectClass": reusable["pageObjectClass"],
                    "pageObjectVar": reusable["pageObjectVar"],
                    "method": reusable["method"],
                    "args": canon.get("args", []),
                })
                continue

            resolved = resolve_hint_from_inventory(inventory, canon["hint"], canon.get("route_hint"))
            if resolved.get("best_spec"):
                route_name = resolved.get("route_name") or canon.get("route_hint") or "generic"
                class_name = class_name_from_route(route_name)
                source_po = source_by_class.get(class_name)
                if not source_po:
                    source_path = source_po_root / f"{class_name}.js"
                    source_po = {"class": class_name, "path": str(source_path), "file": f"{class_name}.js", "methods": []}
                    source_by_class[class_name] = source_po

                patch = patches.setdefault(class_name, {"source": source_po["path"], "locators": {}, "methods": []})
                if action == "login":
                    _ensure_login_specs(patch["locators"], inventory)
                locator_key = locator_key_from_hint(canon["hint"])
                patch["locators"].setdefault(locator_key, resolved["best_spec"])
                method_name = _method_name(action, canon["hint"])
                method_block = _build_method(action, method_name, locator_key, canon)
                if method_block not in patch["methods"]:
                    patch["methods"].append(method_block)

                page_var = class_name[0].lower() + class_name[1:]
                step_results.append({
                    "step_id": step["id"],
                    "raw": step["raw"],
                    "mapped": True,
                    "type": "method",
                    "pageObjectClass": class_name,
                    "pageObjectVar": page_var,
                    "method": method_name,
                    "args": canon.get("args", []),
                })
                continue

            # direct fallback if no resolved locator
            direct_code = None
            if action == "open_page":
                direct_code = "await page.goto(baseUrl);"
            if direct_code:
                step_results.append({
                    "step_id": step["id"],
                    "raw": step["raw"],
                    "mapped": True,
                    "type": "direct",
                    "code": direct_code,
                    "args": [],
                })
                continue

            item = {"step_id": step["id"], "raw": step["raw"], "mapped": False, "reason": "No reusable method or live DOM locator found"}
            step_results.append(item)
            method_registry["unmapped_steps"].append(item)

        method_registry["scenarios"].append({"title": scenario["title"], "steps": step_results})

    patched_files = []
    for class_name, patch in patches.items():
        source_path = Path(patch["source"])
        output_path = patched_root / source_path.name
        if source_path.exists():
            patch_pageobject_file(str(source_path), str(output_path), class_name, patch["locators"], patch["methods"])
        else:
            create_pageobject_file(str(output_path), class_name, patch["locators"], patch["methods"])
        patched_files.append(str(output_path))

    registry_path = Path(output_dir) / "method_registry.json"
    write_text(str(registry_path), json.dumps(method_registry, indent=2))
    return {"patched_files": patched_files, "patched_root": str(patched_root), "registry_file": str(registry_path)}
