import json
from pathlib import Path

from src.utils.fs import ensure_dir
from src.utils.text import slugify
from src.po.reuse_index import load_pageobject_index

def _render_imports(pageobjects, import_root: str) -> str:
    return "\n".join([f"import {{ {po['class']} }} from '{import_root}/{po['file']}';" for po in pageobjects])

def _render_inits(pageobjects) -> str:
    return "\n".join([f"  const {po['var']} = new {po['class']}(page);" for po in pageobjects])

def _render_step(step: dict) -> str:
    label = step.get("raw", "").replace("'", "")
    if not step.get("mapped"):
        reason = step.get("reason", "Unmapped step")
        return (
            f"  await test.step('{step['step_id']} - {label}', async () => {{\n"
            f"    throw new Error({json.dumps(reason + ': ' + step.get('raw', ''))});\n"
            f"  }});"
        )

    if step.get("type") == "direct":
        return (
            f"  await test.step('{step['step_id']} - {label}', async () => {{\n"
            f"    {step['code']}\n"
            f"  }});"
        )

    args = step.get("args", [])
    arg_str = ", ".join(args)
    call = f"{step['pageObjectVar']}.{step['method']}({arg_str})" if arg_str else f"{step['pageObjectVar']}.{step['method']}()"
    return (
        f"  await test.step('{step['step_id']} - {label}', async () => {{\n"
        f"    await {call};\n"
        f"  }});"
    )

def _load_registry(output_dir: str) -> dict:
    path = Path(output_dir) / "method_registry.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"scenarios": [], "unmapped_steps": []}

def _load_test_data(test_data_file: str) -> dict:
    if test_data_file and Path(test_data_file).exists():
        return json.loads(Path(test_data_file).read_text(encoding="utf-8"))
    return {
        "username": "demo@example.com",
        "password": "Password@123",
        "invalidUsername": "invalid@example.com",
        "invalidPassword": "Wrong@123",
        "value": "Sample Value",
        "filePath": "sample.pdf",
    }

def generate_tests(framework_root: str, testcase_file: str, base_url: str, output_dir: str, test_data_file: str = "", page_routes: str = "", page_routes_path: str = ""):
    out_root = Path(output_dir)
    tests_dir = out_root / "generated_tests"
    ensure_dir(str(tests_dir))

    patched_root = str(Path(output_dir) / "patched_framework" / "pageObjects")
    pageobjects = load_pageobject_index(str(Path(framework_root) / "pageObjects"), patched_root)
    if not pageobjects:
        return {"generated_tests": [], "warning": "Run complete-pageobjects first."}

    registry = _load_registry(output_dir)
    test_data = _load_test_data(test_data_file)
    unmapped_file = out_root / "unmapped_steps.json"
    unmapped_file.write_text(json.dumps(registry.get("unmapped_steps", []), indent=2), encoding="utf-8")

    coverage = {
        "scenarios": len(registry.get("scenarios", [])),
        "total_steps": sum(len(s.get("steps", [])) for s in registry.get("scenarios", [])),
        "unmapped_steps": len(registry.get("unmapped_steps", [])),
    }
    (out_root / "coverage_report.json").write_text(json.dumps(coverage, indent=2), encoding="utf-8")

    imports = _render_imports(pageobjects, "../patched_framework/pageObjects")
    inits = _render_inits(pageobjects)

    generated = []
    for idx, scenario in enumerate(registry.get("scenarios", []), start=1):
        title = scenario.get("title", f"Scenario {idx}").replace("'", "")
        step_blocks = "\n".join(_render_step(step) for step in scenario.get("steps", []))
        code = f"""import {{ test, expect }} from '@playwright/test';
{imports}

const baseUrl = {base_url!r};
const testData = {json.dumps(test_data, indent=2)};

test('TC_{idx:03d} - {title}', async ({{ page }}) => {{
{inits}
{step_blocks}
}});
"""
        file_name = f"TC_{idx:03d}_{slugify(title)}.spec.js"
        file_path = tests_dir / file_name
        file_path.write_text(code, encoding="utf-8")
        generated.append(str(file_path))

    return {
        "generated_tests": generated,
        "registry_file": str(Path(output_dir) / "method_registry.json"),
        "unmapped_steps_file": str(unmapped_file),
        "coverage_report": str(out_root / "coverage_report.json"),
    }
