import json
import re
from pathlib import Path
from typing import Dict, List, Optional

TEST_ID_ATTRS = ["data-testid", "data-test", "data-qa", "data-cy"]

def load_inventory(path: str) -> Dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))

def stable_id(value: str) -> bool:
    return bool(value and not re.search(r"\d{5,}", value))

def candidate_rank(strategy: str) -> int:
    return {"testid": 100, "id": 95, "name": 90, "label": 85, "placeholder": 80, "role": 75, "text": 70, "css": 60}.get(strategy, 0)

def build_candidates(el: Dict) -> List[Dict]:
    cands: List[Dict] = []
    attrs = el.get("attrs", {})
    tag = el.get("tag", "")
    text = el.get("text", "")
    elem_id = el.get("id", "")
    name = el.get("name", "")
    placeholder = el.get("placeholder", "")
    aria = el.get("ariaLabel", "")
    role = el.get("role", "")
    etype = el.get("type", "")

    for attr in TEST_ID_ATTRS:
        if attrs.get(attr):
            cands.append({"strategy": "css", "spec": {"type": "css", "value": f'[{attr}="{attrs[attr]}"]'}, "reason": attr})
    if stable_id(elem_id):
        cands.append({"strategy": "css", "spec": {"type": "css", "value": f'#{elem_id}'}, "reason": "stable id"})
    if name:
        cands.append({"strategy": "css", "spec": {"type": "css", "value": f'[name="{name}"]'}, "reason": "name"})
    if aria:
        cands.append({"strategy": "label", "spec": {"type": "label", "value": aria}, "reason": "aria-label"})
    if placeholder:
        cands.append({"strategy": "placeholder", "spec": {"type": "placeholder", "value": placeholder}, "reason": "placeholder"})
    if role and text:
        cands.append({"strategy": "role", "spec": {"type": "role", "role": role, "name": text[:40], "flags": "i"}, "reason": "role + name"})
    if tag == "button" and text:
        cands.append({"strategy": "role", "spec": {"type": "role", "role": "button", "name": text[:40], "flags": "i"}, "reason": "button text"})
    if tag == "a" and text:
        cands.append({"strategy": "role", "spec": {"type": "role", "role": "link", "name": text[:40], "flags": "i"}, "reason": "link text"})
    if text:
        cands.append({"strategy": "text", "spec": {"type": "text", "value": text[:60]}, "reason": "visible text"})
    css = tag or "*"
    if etype:
        css += f'[type="{etype}"]'
    cands.append({"strategy": "css", "spec": {"type": "css", "value": css}, "reason": "css fallback"})
    return cands

def score_hint_against_element(hint: str, el: Dict) -> int:
    tokens = [t for t in re.split(r"[\s_]+", hint.lower()) if t]
    hay = " ".join([
        (el.get("text") or "").lower(),
        (el.get("id") or "").lower(),
        (el.get("name") or "").lower(),
        (el.get("placeholder") or "").lower(),
        (el.get("ariaLabel") or "").lower(),
        (el.get("role") or "").lower(),
        (el.get("type") or "").lower(),
        " ".join([f"{k} {v}".lower() for k, v in (el.get("attrs") or {}).items()]),
    ])
    return sum(1 for t in tokens if t in hay)

def resolve_hint_from_inventory(inventory: Dict, hint: str, route_name: Optional[str] = None) -> Dict:
    candidates: List[Dict] = []
    for page in inventory.get("pages", []):
        if route_name and page.get("name") != route_name:
            continue
        for el in page.get("elements", []):
            score = score_hint_against_element(hint, el)
            if score <= 0:
                continue
            for cand in build_candidates(el):
                candidates.append({
                    "score": score + candidate_rank(cand["strategy"]) / 100.0,
                    "page": page.get("name"),
                    **cand
                })
    candidates.sort(key=lambda x: x["score"], reverse=True)
    if not candidates:
        return {"hint": hint, "best_spec": None, "route_name": route_name, "alternatives": []}
    best = candidates[0]
    return {
        "hint": hint,
        "best_spec": best["spec"],
        "route_name": best["page"],
        "best_strategy": best["strategy"],
        "alternatives": [{"spec": x["spec"], "strategy": x["strategy"], "page": x["page"]} for x in candidates[:5]],
    }
