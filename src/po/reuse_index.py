import re
from pathlib import Path
from typing import Dict, List

def load_pageobject_index(framework_root: str, patched_root: str = "") -> List[Dict]:
    roots = []
    if patched_root:
        roots.append(Path(patched_root))
    roots.append(Path(framework_root))

    seen = set()
    pageobjects: List[Dict] = []

    for root in roots:
        if not root.exists():
            continue
        for p in root.rglob("*.js"):
            key = str(p.resolve())
            if key in seen:
                continue
            txt = p.read_text(encoding="utf-8", errors="ignore")
            cls_match = re.search(r"export class (\w+)|class (\w+)", txt)
            if not cls_match:
                continue
            cls = cls_match.group(1) or cls_match.group(2)
            methods = [m.group(1) for m in re.finditer(r"async (\w+)\(", txt)]
            pageobjects.append({
                "file": p.name,
                "path": str(p),
                "class": cls,
                "var": cls[0].lower() + cls[1:],
                "methods": methods,
            })
            seen.add(key)
    return pageobjects

def find_reusable_method(pageobjects: List[Dict], action: str, hint: str, method_hint: str):
    hint_tokens = set(re.findall(r"[a-z0-9]+", (hint or "").lower()))
    best = None
    best_score = -1

    for po in pageobjects:
        for method in po["methods"]:
            ml = method.lower()
            score = 0
            if method_hint and method_hint.lower() in ml:
                score += 5
            if action == "verify" and "verify" in ml:
                score += 4
            if action == "click" and ("click" in ml or "open" in ml):
                score += 3
            if action == "fill" and "fill" in ml:
                score += 3
            if action == "select" and "select" in ml:
                score += 3
            if action == "upload" and "upload" in ml:
                score += 3
            for token in hint_tokens:
                if token in ml:
                    score += 1
            if score > best_score:
                best_score = score
                best = {
                    "pageObjectClass": po["class"],
                    "pageObjectVar": po["var"],
                    "method": method,
                }

    return best if best_score >= 3 else None
