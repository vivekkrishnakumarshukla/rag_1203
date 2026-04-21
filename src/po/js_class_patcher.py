import json
import re
from pathlib import Path
from typing import Dict, List
from src.utils.fs import write_text

HELPER_METHODS = """
  _resolveLocator(spec) {
    if (!spec) throw new Error('Missing locator spec');
    if (spec.type === 'css') return this.page.locator(spec.value);
    if (spec.type === 'label') return this.page.getByLabel(spec.value);
    if (spec.type === 'placeholder') return this.page.getByPlaceholder(spec.value);
    if (spec.type === 'text') return this.page.getByText(spec.value);
    if (spec.type === 'role') return this.page.getByRole(spec.role, { name: new RegExp(spec.name, spec.flags || 'i') });
    throw new Error('Unsupported locator spec type: ' + spec.type);
  }

  locator(name) {
    return this._resolveLocator(this.constructor.locators[name]);
  }
"""

def _find_class_name(source: str) -> str | None:
    m = re.search(r"export class (\w+)|class (\w+)", source)
    if not m:
        return None
    return m.group(1) or m.group(2)

def _class_bounds(source: str):
    m = re.search(r"(export\s+class\s+\w+\s*\{)|(class\s+\w+\s*\{)", source)
    if not m:
        return None
    start = m.end() - 1
    depth = 0
    for i in range(start, len(source)):
        ch = source[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return start, i
    return None

def _ensure_constructor_and_helpers(source: str) -> str:
    if "_resolveLocator(spec)" in source and "locator(name)" in source:
        return source
    bounds = _class_bounds(source)
    if not bounds:
        return source
    start, end = bounds
    body = source[start+1:end].rstrip()

    if "constructor(" not in body:
        body = "\n  constructor(page) {\n    this.page = page;\n  }\n" + body

    if "_resolveLocator(spec)" not in body:
        body += "\n" + HELPER_METHODS.rstrip() + "\n"

    return source[:start+1] + body + source[end:]

def _ensure_static_locators(source: str, class_name: str, locators: Dict) -> str:
    block = f"{class_name}.locators = {json.dumps(locators, indent=2)};\n"
    assign_pattern = re.compile(rf"{re.escape(class_name)}\.locators\s*=\s*\{{.*?\}}\s*;", re.S)
    if assign_pattern.search(source):
        existing = assign_pattern.search(source).group(0)
        try:
            existing_json = re.search(r"=\s*(\{.*\})\s*;", existing, re.S).group(1)
            merged = json.loads(existing_json)
        except Exception:
            merged = {}
        merged.update(locators)
        new_block = f"{class_name}.locators = {json.dumps(merged, indent=2)};\n"
        return assign_pattern.sub(new_block, source)
    return source.rstrip() + "\n\n" + block

def _insert_methods(source: str, method_blocks: List[str]) -> str:
    bounds = _class_bounds(source)
    if not bounds:
        return source
    start, end = bounds
    body = source[start+1:end].rstrip()
    for method in method_blocks:
        name_match = re.search(r"async\s+(\w+)\(", method)
        if name_match and re.search(rf"async\s+{re.escape(name_match.group(1))}\(", body):
            continue
        body += "\n\n" + method.rstrip() + "\n"
    return source[:start+1] + body + source[end:]

def patch_pageobject_file(source_path: str, output_path: str, class_name: str, locators: Dict, method_blocks: List[str]) -> str:
    source = Path(source_path).read_text(encoding="utf-8", errors="ignore")
    source = _ensure_constructor_and_helpers(source)
    source = _insert_methods(source, method_blocks)
    source = _ensure_static_locators(source, class_name, locators)
    write_text(output_path, source)
    return output_path

def create_pageobject_file(output_path: str, class_name: str, locators: Dict, method_blocks: List[str]) -> str:
    methods = "\n\n".join(method_blocks)
    content = f"""export class {class_name} {{
  constructor(page) {{
    this.page = page;
  }}
{HELPER_METHODS}
{methods}
}}

{class_name}.locators = {json.dumps(locators, indent=2)};
"""
    write_text(output_path, content)
    return output_path
