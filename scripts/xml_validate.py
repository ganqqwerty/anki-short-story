#!/usr/bin/env python3
"""Compare module_structure.xml against the codebase and report discrepancies.

Parses the XML with stdlib xml.etree.ElementTree and compares against the
live codebase inventory from xml_inventory.py.

Must be run with Anki's Python and PYTHONPATH=addon.
"""

from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

# Allow importing sibling script
sys.path.insert(0, str(Path(__file__).resolve().parent))
from xml_inventory import build_inventory  # noqa: E402

XML_PATH = Path(__file__).resolve().parent.parent / "module_structure.xml"


# ---------------------------------------------------------------------------
# XML parsing
# ---------------------------------------------------------------------------

def _parse_xml() -> dict:
    """Parse module_structure.xml into a comparable structure."""
    tree = ET.parse(XML_PATH)
    root = tree.getroot()

    # Parse layers
    layers: dict[str, str] = {}  # module_name → layer
    layers_el = root.find("layers")
    if layers_el is not None:
        for layer_el in layers_el.findall("layer"):
            layer_name = layer_el.get("name", "")
            for mod_el in layer_el.findall("module"):
                if mod_el.text:
                    layers[mod_el.text.strip()] = layer_name

    # Parse modules
    modules: dict[str, dict] = {}
    modules_el = root.find("modules")
    if modules_el is not None:
        for mod_el in modules_el.findall("module"):
            name = mod_el.get("name", "")
            xml_file = mod_el.get("file", "")
            layer = mod_el.get("layer", "")
            is_leaf = mod_el.get("leaf", "") == "true"
            description = mod_el.get("description", "")

            # Parse imports
            imports: list[str] = []
            imports_el = mod_el.find("imports")
            if imports_el is not None:
                for imp_el in imports_el.findall("import"):
                    imp_module = imp_el.get("module", "")
                    if imp_module:
                        imports.append(imp_module)

            # Parse public API
            api_functions: list[str] = []
            api_classes: list[str] = []
            api_constants: list[str] = []
            api_el = mod_el.find("public_api")
            if api_el is not None:
                for item in api_el:
                    if item.tag == "function":
                        fn_name = item.get("name", "")
                        if fn_name:
                            # Strip class prefix (e.g. "StoryWebDialog.open_if_cards(...)" → just the name)
                            api_functions.append(fn_name.split("(")[0])
                    elif item.tag == "method":
                        fn_name = item.get("name", "")
                        if fn_name:
                            api_functions.append(fn_name.split("(")[0])
                    elif item.tag == "class":
                        cls_name = item.get("name", "")
                        if cls_name:
                            api_classes.append(cls_name)
                    elif item.tag == "constant":
                        const_name = item.get("name", "")
                        if const_name:
                            api_constants.append(const_name)

            modules[name] = {
                "file": xml_file,
                "layer": layer,
                "is_leaf": is_leaf,
                "description": description,
                "imports": sorted(imports),
                "functions": sorted(api_functions),
                "classes": sorted(api_classes),
                "constants": sorted(api_constants),
            }

    # Parse dependencies
    deps: set[tuple[str, str]] = set()
    deps_el = root.find("dependencies")
    if deps_el is not None:
        for dep_el in deps_el.findall("dependency"):
            from_mod = dep_el.get("from", "")
            to_mod = dep_el.get("to", "")
            if from_mod and to_mod:
                deps.add((from_mod, to_mod))

    # Parse statistics
    stats: dict[str, int] = {}
    stats_el = root.find("statistics")
    if stats_el is not None:
        for child in stats_el:
            if child.text and child.text.strip().isdigit():
                stats[child.tag] = int(child.text.strip())

    return {
        "layers": layers,
        "modules": modules,
        "dependencies": deps,
        "statistics": stats,
    }


# ---------------------------------------------------------------------------
# XML layer mapping
# ---------------------------------------------------------------------------

# The inventory uses conftest layers; the XML uses its own layer names.
# conftest 'pure' covers both XML 'pure' and 'leaf'.
# conftest 'settings_tab' maps to XML 'settings'.

_CONFTEST_TO_XML_LAYER = {
    "entry": "entry",
    "ui": "ui",
    "settings": "settings",
    "settings_tab": "settings",
    "pure": "pure",  # leaf modules are detected by is_leaf
}


# ---------------------------------------------------------------------------
# Comparison
# ---------------------------------------------------------------------------

def validate() -> list[str]:
    """Compare XML against codebase. Returns list of discrepancy messages."""
    xml = _parse_xml()
    inv = build_inventory()

    issues: list[str] = []

    # Build inventory lookup
    inv_modules: dict[str, dict] = {}
    for m in inv["modules"]:
        inv_modules[m["name"]] = m

    xml_module_names = set(xml["modules"].keys())
    inv_module_names = set(inv_modules.keys())

    # Normalize: XML uses "settings" for packages, inventory uses "settings/__init__"
    # Build a mapping for package-style names
    def _normalize(name: str) -> str:
        """Normalize package names: 'settings' ↔ 'settings/__init__'."""
        if name.endswith("/__init__"):
            return name
        # Check if it's a package reference (no __init__ but matches a /__init__ in inventory)
        if name + "/__init__" in inv_module_names:
            return name + "/__init__"
        return name

    # Normalize XML module names for comparison
    xml_normalized: dict[str, str] = {}  # normalized → original XML name
    for name in xml_module_names:
        xml_normalized[_normalize(name)] = name

    # 1. Missing modules (in codebase but not in XML)
    missing = inv_module_names - set(xml_normalized.keys())
    for m in sorted(missing):
        issues.append(f"MISSING: Module '{m}' exists in codebase but not in XML")

    # 2. Stale modules (in XML but file deleted)
    stale = set(xml_normalized.keys()) - inv_module_names
    for m in sorted(stale):
        orig = xml_normalized[m]
        issues.append(f"STALE: Module '{orig}' is in XML but not found in codebase")

    # 3. Per-module checks (for modules present in both)
    common = inv_module_names & set(xml_normalized.keys())
    for mod_name in sorted(common):
        xml_orig_name = xml_normalized[mod_name]
        xml_mod = xml["modules"][xml_orig_name]
        inv_mod = inv_modules[mod_name]

        # 3a. Layer check
        inv_xml_layer = _CONFTEST_TO_XML_LAYER.get(inv_mod["conftest_layer"], inv_mod["conftest_layer"])
        xml_layer = xml_mod["layer"]
        # Special case: XML 'leaf' is a subset of 'pure' in conftest
        if xml_layer == "leaf" and inv_xml_layer == "pure":
            pass  # OK — leaf is within pure in conftest
        elif xml_layer != inv_xml_layer:
            issues.append(
                f"LAYER: Module '{mod_name}' — XML says '{xml_layer}', "
                f"conftest says '{inv_mod['conftest_layer']}' (maps to '{inv_xml_layer}')"
            )

        # 3b. Import drift — normalize package names
        xml_imports = {_normalize(i) for i in xml_mod["imports"]}
        inv_imports = set(inv_mod["imports"])
        added = inv_imports - xml_imports
        removed = xml_imports - inv_imports
        for imp in sorted(added):
            issues.append(f"IMPORT_ADDED: Module '{mod_name}' imports '{imp}' (not in XML)")
        for imp in sorted(removed):
            issues.append(f"IMPORT_REMOVED: Module '{mod_name}' XML lists import '{imp}' (not found in codebase)")

        # 3c. Leaf attribute
        if inv_mod["is_leaf"] and not xml_mod["is_leaf"]:
            issues.append(f"LEAF: Module '{mod_name}' has no internal imports but XML doesn't mark it as leaf=\"true\"")
        if xml_mod["is_leaf"] and not inv_mod["is_leaf"]:
            issues.append(
                f"LEAF: Module '{mod_name}' is marked leaf=\"true\" in XML but imports: "
                f"{', '.join(inv_mod['imports'])}"
            )

        # 3d. Public API drift — functions (includes class methods)
        inv_api = inv_mod["public_api"]
        inv_fn_names = {f["name"] for f in inv_api["functions"]}
        # Also include public class methods as potential function matches
        for cls in inv_api["classes"]:
            for method_name in cls.get("methods", []):
                inv_fn_names.add(method_name)
        xml_fn_names = set(xml_mod["functions"])
        # Normalize: strip class prefix from XML names
        xml_fn_normalized: set[str] = set()
        for fn in xml_fn_names:
            # "StoryWebDialog.open_if_cards" → "open_if_cards" for comparison
            if "." in fn:
                xml_fn_normalized.add(fn.split(".")[-1])
            else:
                xml_fn_normalized.add(fn)
        added_fns = inv_fn_names - xml_fn_normalized
        removed_fns = xml_fn_normalized - inv_fn_names
        for fn in sorted(added_fns):
            issues.append(f"API_ADDED: Module '{mod_name}' has public function '{fn}' not in XML")
        for fn in sorted(removed_fns):
            issues.append(f"API_REMOVED: Module '{mod_name}' XML lists function '{fn}' not found in codebase")

        # 3e. Public API drift — classes
        inv_cls_names = {c["name"] for c in inv_api["classes"]}
        xml_cls_names = set(xml_mod["classes"])
        added_cls = inv_cls_names - xml_cls_names
        removed_cls = xml_cls_names - inv_cls_names
        for cls in sorted(added_cls):
            issues.append(f"API_ADDED: Module '{mod_name}' has public class '{cls}' not in XML")
        for cls in sorted(removed_cls):
            issues.append(f"API_REMOVED: Module '{mod_name}' XML lists class '{cls}' not found in codebase")

        # 3f. Public API drift — constants
        inv_const_names = {c["name"] for c in inv_api["constants"]}
        xml_const_names = set(xml_mod["constants"])
        added_const = inv_const_names - xml_const_names
        removed_const = xml_const_names - inv_const_names
        for c in sorted(added_const):
            issues.append(f"API_ADDED: Module '{mod_name}' has public constant '{c}' not in XML")
        for c in sorted(removed_const):
            issues.append(f"API_REMOVED: Module '{mod_name}' XML lists constant '{c}' not found in codebase")

    # 4. Dependency section consistency — normalize package names
    xml_deps: set[tuple[str, str]] = set()
    for frm, to in xml["dependencies"]:
        xml_deps.add((_normalize(frm), _normalize(to)))
    inv_deps: set[tuple[str, str]] = set()
    for dep in inv["dependencies"]:
        inv_deps.add((dep["from"], dep["to"]))

    added_deps = inv_deps - xml_deps
    removed_deps = xml_deps - inv_deps
    for frm, to in sorted(added_deps):
        issues.append(f"DEP_ADDED: Dependency '{frm}' → '{to}' exists in codebase but not in XML <dependencies>")
    for frm, to in sorted(removed_deps):
        issues.append(f"DEP_REMOVED: Dependency '{frm}' → '{to}' is in XML <dependencies> but not found in codebase")

    # 5. Statistics accuracy
    xml_stats = xml["statistics"]
    inv_stats = inv["statistics"]
    for key in ["total_modules", "leaf_modules", "total_dependencies"]:
        xml_val = xml_stats.get(key)
        inv_val = inv_stats.get(key)
        if xml_val is not None and inv_val is not None and xml_val != inv_val:
            issues.append(
                f"STAT: <{key}> is {xml_val} in XML but codebase has {inv_val}"
            )

    return issues


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    if not XML_PATH.is_file():
        print(f"ERROR: {XML_PATH} not found", file=sys.stderr)
        raise SystemExit(1)

    issues = validate()

    if not issues:
        print("module_structure.xml is in sync with codebase. No discrepancies found.")
        raise SystemExit(0)

    print(f"Found {len(issues)} discrepancy(ies) between module_structure.xml and codebase:\n")

    # Group by category
    categories: dict[str, list[str]] = {}
    for issue in issues:
        cat = issue.split(":")[0]
        categories.setdefault(cat, []).append(issue)

    for cat, cat_issues in categories.items():
        print(f"--- {cat} ({len(cat_issues)}) ---")
        for issue in cat_issues:
            print(f"  {issue}")
        print()

    raise SystemExit(1)


if __name__ == "__main__":
    main()
