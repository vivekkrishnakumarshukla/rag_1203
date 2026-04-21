# Generic UI RAG Playwright Generator

A generic, site-agnostic framework for turning functional testcases into Playwright JS.

## Core fallback chain

For every testcase step the pipeline does:

1. parse the step into a generic UI action
2. try to reuse an existing pageObject method
3. if no reusable method exists, resolve a live DOM locator from scanned contexts
4. patch/create a pageObject method using that locator
5. if pageObject generation is not possible, emit a direct Playwright fallback statement
6. only then mark the step as unmapped

## What this repo avoids

- no hard-coded ecommerce/login/cart/checkout page names
- no app-specific business logic
- authentication is optional
- routes can be auto-discovered

## Setup

```bash
python3 -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
playwright install
cp .env.example .env
```

## Minimal run on any site

```bash
python -m src.cli generate-e2e samples/framework --testcase-file samples/FunctionalTestcases/testcases.txt --base-url https://www.saucedemo.com --output-dir output/generated
```

## Optional authenticated run

```bash
python -m src.cli save-auth-state --base-url https://www.saucedemo.com --auth-config samples/config/auth_scan.generic.json --state-file .playwright/auth.json
```

```bash
python -m src.cli generate-e2e samples/framework --testcase-file samples/FunctionalTestcases/testcases.txt --base-url https://www.saucedemo.com --auth-config samples/config/auth_scan.generic.json --state-file .playwright/auth.json --output-dir output/generated
```

## Optional codegen fallback

```bash
python -m src.cli assisted-codegen --base-url https://www.saucedemo.com --state-file .playwright/auth.json --output-file output/generated/manual_codegen.js
```

## Outputs

- `output/generated/discovered_routes.json`
- `output/generated/dom_inventory.json`
- `output/generated/method_registry.json`
- `output/generated/patched_framework/pageObjects/*.js`
- `output/generated/generated_tests/*.spec.js`
- `output/generated/coverage_report.json`
- `output/generated/unmapped_steps.json`
