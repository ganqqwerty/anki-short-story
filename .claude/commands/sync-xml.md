Sync `module_structure.xml` with the current codebase state.

## Workflow

1. Run the validation script to detect drift:
   ```
   python3 scripts/dev.py xml-validate
   ```

2. For each discrepancy reported:
   - **MISSING**: A module exists in code but not in XML. Read the source file to understand its purpose, layer, imports, and public API. Add a `<module>` entry to the XML.
   - **STALE**: A module is in XML but the file was deleted. Remove the `<module>` entry and all related `<dependency>` entries.
   - **IMPORT_ADDED / IMPORT_REMOVED**: An import was added or removed. Read the source to understand why, then update the `<imports>` section with an accurate `reason` attribute.
   - **API_ADDED / API_REMOVED**: A public function, class, or constant was added or removed. Update the `<public_api>` section.
   - **LAYER**: Layer assignment differs between XML and `tests/test_architecture/conftest.py`. Verify which is correct and update accordingly.
   - **LEAF**: Leaf attribute is inconsistent. A module is `leaf="true"` if it has zero internal addon imports.
   - **DEP_ADDED / DEP_REMOVED**: A dependency edge is missing or stale. Update `<dependencies>` to match the actual import graph.
   - **STAT**: Statistics are stale. Update `<statistics>` to match actual counts.

3. For import/dependency reasons: read the actual source code to write accurate `reason` attributes. Don't guess — the reason should explain *why* the import exists (what it's used for), not just that it exists.

4. After updating, re-run validation to confirm 0 discrepancies:
   ```
   python3 scripts/dev.py xml-validate
   ```

## Reference

- Inventory script (JSON output): `python3 scripts/dev.py xml-inventory`
- Validation script (diff report): `python3 scripts/dev.py xml-validate`
- Layer definitions: `tests/test_architecture/conftest.py`
- XML file: `module_structure.xml`
