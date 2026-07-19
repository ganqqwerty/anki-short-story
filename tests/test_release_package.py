from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pytest
import scripts.release as release


def _write_minimal_addon(addon_dir: Path) -> None:
    addon_dir.mkdir()
    (addon_dir / "__init__.py").write_text("", encoding="utf-8")
    (addon_dir / "config.json").write_text("{}", encoding="utf-8")
    (addon_dir / "meta.json").write_text('{"api_key": "secret"}', encoding="utf-8")


def test_build_archive_writes_required_anki_manifest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    addon_dir = tmp_path / "addon"
    dist_dir = tmp_path / "dist"
    _write_minimal_addon(addon_dir)
    monkeypatch.setattr(release, "ADDON_DIR", addon_dir)
    monkeypatch.setattr(release, "DIST_DIR", dist_dir)

    archive = release._build_archive("0.2.0")

    with zipfile.ZipFile(archive, "r") as zf:
        names = zf.namelist()
        manifest = json.loads(zf.read("manifest.json").decode("utf-8"))

    assert "manifest.json" in names
    assert "__init__.py" in names
    assert "config.json" in names
    assert "meta.json" not in names
    assert manifest == {
        "homepage": release.ADDON_HOMEPAGE,
        "human_version": "0.2.0",
        "name": release.ADDON_DISPLAY_NAME,
        "package": release.ADDON_PACKAGE,
    }
    release._validate_archive(archive)


def test_validate_archive_rejects_missing_anki_manifest(tmp_path: Path) -> None:
    archive = tmp_path / "broken.ankiaddon"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("__init__.py", "")
        zf.writestr("config.json", "{}")

    with pytest.raises(SystemExit):
        release._validate_archive(archive)
