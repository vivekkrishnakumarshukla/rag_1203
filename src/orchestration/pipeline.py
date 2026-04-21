from pathlib import Path

from src.indexing.framework_indexer import index_framework
from src.dom.site_explorer import discover_routes
from src.dom.context_scanner import scan_contexts
from src.generation.pageobject_generator import complete_pageobjects
from src.generation.test_generator import generate_tests

def run_pipeline(framework_root: str, testcase_file: str, base_url: str, auth_config: str, page_routes: str, state_file: str, index_dir: str, output_dir: str, test_data_file: str = ""):
    index_result = index_framework(framework_root, index_dir)

    discovered_routes_path = str(Path(output_dir) / "discovered_routes.json")
    routes_path = page_routes
    if not routes_path:
        discover_routes(base_url, state_file=state_file, save_to=discovered_routes_path)
        routes_path = discovered_routes_path

    dom_inventory_path = str(Path(output_dir) / "dom_inventory.json")
    scan_contexts(base_url, auth_config, routes_path, state_file, dom_inventory_path)
    patch_result = complete_pageobjects(framework_root, testcase_file, dom_inventory_path, output_dir)
    tests_result = generate_tests(framework_root, testcase_file, base_url, output_dir, test_data_file=test_data_file, page_routes=routes_path)

    return {
        "index": index_result,
        "routes_file": routes_path,
        "dom_inventory": dom_inventory_path,
        "pageobjects": patch_result,
        "tests": tests_result,
    }
