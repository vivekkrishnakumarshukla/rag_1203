import json
from pathlib import Path
import tiktoken

ALLOWED_EXTS = {".js", ".ts", ".json", ".md"}
EXCLUDED_DIRS = {
    "node_modules", ".git", "dist", "build", "coverage", "playwright-report",
    "test-results", ".rag_index", "__pycache__", ".venv", "venv"
}

def estimate_tokens(text: str) -> int:
    enc = tiktoken.get_encoding("cl100k_base")
    return len(enc.encode(text))

def iter_files(root: str):
    root_path = Path(root)
    for p in root_path.rglob("*"):
        if not p.is_file():
            continue
        if any(part in EXCLUDED_DIRS for part in p.parts):
            continue
        if p.suffix.lower() not in ALLOWED_EXTS:
            continue
        if p.stat().st_size > 1_000_000:
            continue
        yield p

def index_framework(root: str, index_dir: str):
    files = list(iter_files(root))
    records = []
    for p in files:
        text = p.read_text(encoding="utf-8", errors="ignore")
        records.append({"file": str(p), "tokens": estimate_tokens(text), "preview": text[:240]})
    out = Path(index_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "metadata.json").write_text(json.dumps(records, indent=2), encoding="utf-8")
    return {"indexed_files": len(files), "index_dir": str(out)}
