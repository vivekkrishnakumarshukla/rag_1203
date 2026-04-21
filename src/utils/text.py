import re
from urllib.parse import urlparse

STEP_PREFIX_RE = re.compile(r"^(given|when|then|and|but)\s+", re.I)

def slugify(text: str) -> str:
    text = re.sub(r"[^a-zA-Z0-9]+", "_", text).strip("_")
    return text.lower() or "generated"

def to_js_identifier(text: str) -> str:
    parts = [p for p in re.split(r"[^a-zA-Z0-9]+", text or "") if p]
    if not parts:
        return "generatedName"
    name = parts[0].lower() + "".join(p[:1].upper() + p[1:] for p in parts[1:])
    if name[0].isdigit():
        name = "n" + name
    return name

def normalize_step_line(line: str) -> str:
    return STEP_PREFIX_RE.sub("", line.strip()).strip()

def route_name_from_url(url: str) -> str:
    parsed = urlparse(url)
    path = (parsed.path or "/").strip("/")
    if not path:
        return "home"
    name = re.sub(r"[^a-zA-Z0-9]+", "_", path)
    return name.lower() or "page"

def class_name_from_route(route_name: str) -> str:
    if not route_name:
        return "GenericContextPage"
    parts = [p for p in re.split(r"[^a-zA-Z0-9]+", route_name) if p]
    return "".join(p[:1].upper() + p[1:] for p in parts) + "ContextPage"

def locator_key_from_hint(hint: str) -> str:
    parts = [p for p in re.split(r"[^a-zA-Z0-9]+", (hint or "").strip()) if p]
    if not parts:
        return "element"
    key = parts[0].lower() + "".join(p[:1].upper() + p[1:] for p in parts[1:])
    if key[0].isdigit():
        key = "n" + key
    return key

def value_key_from_hint(hint: str) -> str:
    text = (hint or "").strip().lower()
    text = re.sub(r"\b(input|field|textbox|box|dropdown|select|button|link|message|label)\b", "", text)
    text = re.sub(r"[^a-z0-9]+", " ", text).strip()
    if not text:
        text = "value"
    return to_js_identifier(text)
