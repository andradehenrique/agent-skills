"""Tests for the canonical ``DESIGN.md`` state parser.

Run directly with Python (pytest is unavailable):

    python3 skills/brand-engine/tests/test_design_md.py
"""

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import design_md as dm  # noqa: E402

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "minimal.design.md"


def test_loads_metadata_and_tokens():
    doc = dm.load_design(FIXTURE)
    assert doc.meta["Propósito"].startswith("Colocar agentes")
    assert doc.meta["Idioma"] == "pt-BR"
    assert doc.tokens["colors"]["primary"] == "#1D3FFF"
    assert doc.brand["design"]["colors"]["canvas"]["hex"] == "#F5F5F2"


def test_maps_dark_overrides():
    doc = dm.load_design(FIXTURE)
    assert list(doc.brand["design"]["theme"]["modes"]) == ["light", "dark"]
    assert doc.tokens["colors"]["dark"]["fg"] == "#F2F2EE"


def test_requires_overview_table():
    text = FIXTURE.read_text(encoding="utf-8").replace("| Campo | Valor |", "")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "DESIGN.md"
        path.write_text(text, encoding="utf-8")
        try:
            dm.load_design(path)
        except dm.DesignError as exc:
            assert "metadata" in str(exc).lower()
        else:
            raise AssertionError("missing metadata table must fail")


def test_resolves_brand_dir_and_legacy_json():
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        (base / "brand").mkdir()
        (base / "brand" / "DESIGN.md").write_text(
            FIXTURE.read_text(encoding="utf-8"), encoding="utf-8"
        )
        assert dm.resolve_design_path(cwd=base) == base / "brand" / "DESIGN.md"
        (base / "brand.json").write_text("{}", encoding="utf-8")
        assert dm.legacy_brand_path(base) == base / "brand.json"


def test_new_design_has_sections_in_order(tmp_path):
    doc = dm.load_design(FIXTURE)
    text = dm.new_design(doc.brand)
    heads = [line[3:].strip() for line in text.splitlines() if line.startswith("## ")]
    assert heads[:4] == ["Overview", "Colors", "Typography", "Layout"]
    # NOTE: `heads` holds section names with the "## " marker stripped, so the
    # two extension headings are checked by name (and as raw "## " lines in the
    # document) rather than as "## Iconography"/"## Recipes" list elements.
    assert "Iconography" in heads and "Recipes" in heads
    assert "## Iconography" in text and "## Recipes" in text
    assert "| Receitas |" in text


def test_apply_compiled_preserves_prose(tmp_path):
    doc = dm.load_design(FIXTURE)
    text = dm.new_design(doc.brand).replace("Frase autoral.", "PROSA PRESERVADA")
    path = tmp_path / "DESIGN.md"
    path.write_text(text, encoding="utf-8")
    updated = dm.apply_compiled(dm.load_design(path), {"colors": {"fg": "#111111"}})
    assert "PROSA PRESERVADA" in updated
    assert 'fg: "#111111"' in updated


if __name__ == "__main__":
    import inspect

    failures = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                if "tmp_path" in inspect.signature(fn).parameters:
                    with tempfile.TemporaryDirectory() as tmp:
                        fn(Path(tmp))
                else:
                    fn()
            except Exception as exc:  # noqa: BLE001 - stdlib runner reports every failure
                failures += 1
                print(f"FAIL {name}: {type(exc).__name__}: {exc}")
            else:
                print(f"PASS {name}")
    raise SystemExit(1 if failures else 0)
