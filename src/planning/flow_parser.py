import re
from pathlib import Path
from typing import Dict, List
from src.utils.text import normalize_step_line, value_key_from_hint

OPEN_VERBS = ["open", "navigate", "go to", "visit"]
CLICK_VERBS = ["click", "press", "tap", "continue", "next", "finish", "submit", "close", "remove", "add"]
FILL_VERBS = ["enter", "type", "fill", "input", "provide"]
SELECT_VERBS = ["select", "choose", "pick"]
UPLOAD_VERBS = ["upload", "attach", "browse"]
VERIFY_VERBS = ["verify", "validate", "check", "ensure", "displayed", "shown", "visible", "appears", "present"]

def parse_scenarios_from_file(testcase_file: str) -> List[Dict]:
    text = Path(testcase_file).read_text(encoding="utf-8", errors="ignore")
    lines = [line.rstrip() for line in text.splitlines()]
    scenarios = []
    current_title = None
    current_steps = []

    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if line.lower().startswith("scenario:"):
            if current_title:
                scenarios.append({"title": current_title, "steps": current_steps[:]})
            current_title = line.split(":", 1)[1].strip() or "Scenario"
            current_steps = []
            continue
        normalized = normalize_step_line(line)
        if current_title is None:
            current_title = normalized
            continue
        current_steps.append({"id": f"S{len(current_steps)+1:02d}", "raw": line, "normalized": normalized})

    if current_title:
        scenarios.append({"title": current_title, "steps": current_steps[:]})

    if not scenarios:
        blocks = [b.strip() for b in re.split(r"\n\s*\n", text) if b.strip()]
        for block in blocks:
            parts = [x.strip() for x in block.splitlines() if x.strip()]
            title = parts[0]
            steps = [{"id": f"S{idx:02d}", "raw": s, "normalized": s} for idx, s in enumerate(parts[1:], start=1)]
            scenarios.append({"title": title, "steps": steps})
    return scenarios

def _contains_any(text: str, phrases: List[str]) -> bool:
    return any(p in text for p in phrases)

def _extract_target(text: str) -> str:
    s = text.strip()
    s = re.sub(r"^(the user|user)\s+", "", s, flags=re.I)
    s = re.sub(r"^(is on|is in)\s+", "", s, flags=re.I)
    s = re.sub(r"^(click|press|tap|open|navigate to|go to|visit|enter|type|fill|input|provide|select|choose|pick|upload|attach|verify|validate|check|ensure)\s+", "", s, flags=re.I)
    s = re.sub(r"\b(should be displayed|should be shown|should appear|is visible|is displayed|is shown)\b", "", s, flags=re.I)
    s = re.sub(r"\s+", " ", s).strip(" .")
    return s or "target element"

def _route_hint_from_target(target: str) -> str | None:
    t = target.lower()
    if "login" in t or "sign in" in t:
        return "login"
    if "popup" in t or "modal" in t:
        return "popup"
    if "wizard" in t or "step" in t:
        return "wizard"
    return None

def canonicalize_step(step_text: str) -> Dict:
    s = step_text.lower().strip()
    target = _extract_target(step_text)
    route_hint = _route_hint_from_target(target)

    # Common paired-login fallback without hard app binding
    if re.search(r"username", s) and re.search(r"password", s) and _contains_any(s, FILL_VERBS + ["log in", "login", "sign in"]):
        return {
            "action": "login",
            "hint": "login form",
            "route_hint": route_hint or "login",
            "args": ["testData.username", "testData.password"],
            "method_hint": "login",
        }

    if _contains_any(s, OPEN_VERBS) or re.search(r"\bis on\b|\bis in\b", s):
        return {
            "action": "open_page",
            "hint": target,
            "route_hint": route_hint,
            "args": ["baseUrl"] if "page" in target.lower() or "login" in target.lower() else [],
            "method_hint": "open",
        }

    if _contains_any(s, FILL_VERBS):
        return {
            "action": "fill",
            "hint": target,
            "route_hint": route_hint,
            "args": [f"testData.{value_key_from_hint(target)}"],
            "method_hint": "fill",
        }

    if _contains_any(s, SELECT_VERBS):
        return {
            "action": "select",
            "hint": target,
            "route_hint": route_hint,
            "args": [f"testData.{value_key_from_hint(target)}"],
            "method_hint": "select",
        }

    if _contains_any(s, UPLOAD_VERBS):
        return {
            "action": "upload",
            "hint": target,
            "route_hint": route_hint,
            "args": [f"testData.{value_key_from_hint(target) or 'filePath'}"],
            "method_hint": "upload",
        }

    if _contains_any(s, CLICK_VERBS):
        return {
            "action": "click",
            "hint": target,
            "route_hint": route_hint,
            "args": [],
            "method_hint": "click",
        }

    if _contains_any(s, VERIFY_VERBS):
        return {
            "action": "verify",
            "hint": target,
            "route_hint": route_hint,
            "args": [],
            "method_hint": "verify",
        }

    if "popup" in s or "new window" in s or "new tab" in s:
        return {
            "action": "switch_popup",
            "hint": target,
            "route_hint": "popup",
            "args": [],
            "method_hint": "switchPopup",
        }

    if "frame" in s or "iframe" in s:
        return {
            "action": "switch_frame",
            "hint": target,
            "route_hint": "frame",
            "args": [],
            "method_hint": "switchFrame",
        }

    return {
        "action": "unmapped",
        "hint": target or step_text,
        "route_hint": route_hint,
        "args": [],
        "method_hint": "",
    }
