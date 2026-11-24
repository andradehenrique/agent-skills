"""Tests for the one-way ``brand.json`` v2 -> ``DESIGN.md`` migration.

The v2 fixture JSONs stay in ``fixtures/`` for this migration only; every other
test reads the committed ``*.design.md`` siblings.

Run directly with Python (pytest is unavailable):

    python3 skills/brand-engine/tests/test_migrate.py
"""

import contextlib
import copy
import io
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import design_md as dm  # noqa: E402
import migrate_brand_json as migrate  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "fixtures"
FIXTURE_NAMES = ("forno-e-brasa", "luxury", "brutalist", "omnia")

DIRECTION_RECIPE = {
    "editorial": "editorial",
    "structured": "launch",
    "poster": "poster",
    "minimal": "showcase",
}


def _without_recipe_rows(text):
    """Drop the recipe rows: the migration seeds ``Receitas`` (asserted apart)."""

    return "\n".join(
        line
        for line in text.split("\n")
        if not line.strip().startswith(("| Receita |", "| Receitas |"))
    )


def test_migrates_v2_json_to_design_md(tmp_path):
    out = tmp_path / "brand"
    path = migrate.migrate(FIXTURES / "forno-e-brasa.brand.json", out)
    assert path == out / "DESIGN.md"
    text = path.read_text(encoding="utf-8")
    assert "## Overview" in text and "| Aceite | false |" in text
    doc = dm.load_design(path)
    assert doc.brand["design"]["colors"]["primary"]["hex"] == "#A6402F"


def test_existing_brand_migrates_as_real_by_default(tmp_path):
    path = migrate.migrate(FIXTURES / "omnia.brand.json", tmp_path / "brand")
    text = path.read_text(encoding="utf-8")
    doc = dm.load_design(path)

    assert doc.brand["content"] == "real"
    assert doc.brand["demo"] == {}
    assert "| Conteúdo | real |" in text
    assert "## Demo" not in text
    assert "[placeholder" in text


def test_content_flag_selects_demo(tmp_path):
    path = migrate.migrate(
        FIXTURES / "omnia.brand.json", tmp_path / "brand", content="demo"
    )
    text = path.read_text(encoding="utf-8")
    doc = dm.load_design(path)

    assert doc.brand["content"] == "demo"
    assert "| Conteúdo | demo |" in text
    assert "## Demo" in text
    assert "| Métrica 4 |" in text
    assert doc.brand["demo"]["Empresa"].strip()


def test_recipe_mapping_from_direction(tmp_path):
    data = json.loads((FIXTURES / "omnia.brand.json").read_text(encoding="utf-8"))
    data["design"]["composition"]["direction"] = "structured"
    source = tmp_path / "brand.json"
    source.write_text(json.dumps(data), encoding="utf-8")
    path = migrate.migrate(source, tmp_path / "brand")
    doc = dm.load_design(path)
    assert doc.brand["design"]["composition"]["recipes"]["onepage"] == "launch"


def test_every_direction_maps_its_onepage_recipe(tmp_path):
    source_brand = json.loads(
        (FIXTURES / "omnia.brand.json").read_text(encoding="utf-8")
    )
    for direction, recipe in DIRECTION_RECIPE.items():
        data = copy.deepcopy(source_brand)
        data["design"]["composition"]["direction"] = direction
        source = tmp_path / f"{direction}.brand.json"
        source.write_text(json.dumps(data), encoding="utf-8")
        path = migrate.migrate(source, tmp_path / direction)
        doc = dm.load_design(path)
        composition = doc.brand["design"]["composition"]
        assert composition["direction"] == direction
        assert composition["recipes"]["onepage"] == recipe


def test_recipe_map_covers_every_format(tmp_path):
    path = migrate.migrate(FIXTURES / "forno-e-brasa.brand.json", tmp_path / "brand")
    doc = dm.load_design(path)
    assert doc.brand["design"]["composition"]["recipes"] == {
        "onepage": "editorial",
        "report": "document",
        "manual": "document",
        "brand-kit": "document",
        "app": "app",
        "deck": "poster",
        "social": "poster",
        "blank": "poster",
    }


def test_keeps_explicit_v2_recipe_map(tmp_path):
    data = json.loads((FIXTURES / "omnia.brand.json").read_text(encoding="utf-8"))
    data["design"]["composition"]["direction"] = "structured"
    data["design"]["composition"]["recipes"] = {"onepage": "poster"}
    data["design"]["composition"]["recipe"] = "catalog"
    source = tmp_path / "brand.json"
    source.write_text(json.dumps(data), encoding="utf-8")
    path = migrate.migrate(source, tmp_path / "brand")
    composition = dm.load_design(path).brand["design"]["composition"]
    assert composition["recipes"]["onepage"] == "poster"
    assert composition["recipes"]["report"] == "document"
    assert composition["recipe"] == "catalog"


def test_refuses_overwrite(tmp_path):
    out = tmp_path / "brand"
    migrate.migrate(FIXTURES / "forno-e-brasa.brand.json", out)
    try:
        migrate.migrate(FIXTURES / "forno-e-brasa.brand.json", out)
    except FileExistsError:
        pass
    else:
        raise AssertionError("migration must not overwrite without --force")


def test_force_overwrites(tmp_path):
    out = tmp_path / "brand"
    path = migrate.migrate(FIXTURES / "forno-e-brasa.brand.json", out)
    path.write_text("stale", encoding="utf-8")
    again = migrate.migrate(FIXTURES / "forno-e-brasa.brand.json", out, force=True)
    assert again == path
    assert "## Overview" in again.read_text(encoding="utf-8")


def test_never_deletes_the_source_json(tmp_path):
    source = tmp_path / "brand.json"
    source.write_text(
        (FIXTURES / "luxury.brand.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    migrate.migrate(source, tmp_path / "brand")
    assert source.is_file()


def test_rejects_non_v2_json(tmp_path):
    source = tmp_path / "brand.json"
    source.write_text(json.dumps({"version": 1, "name": "Old"}), encoding="utf-8")
    try:
        migrate.migrate(source, tmp_path / "brand")
    except ValueError as exc:
        assert "version" in str(exc).lower()
    else:
        raise AssertionError("a non-v2 brand.json must fail loudly")
    assert not (tmp_path / "brand" / "DESIGN.md").exists()


def test_main_cli(tmp_path):
    out = tmp_path / "brand"
    argv = ["--brand", str(FIXTURES / "luxury.brand.json"), "--out", str(out)]
    with contextlib.redirect_stdout(io.StringIO()):
        assert migrate.main(argv) == 0
    path = out / "DESIGN.md"
    assert path.is_file()
    with contextlib.redirect_stderr(io.StringIO()):
        assert migrate.main(argv) == 2  # already migrated: needs --force
    with contextlib.redirect_stdout(io.StringIO()):
        assert migrate.main(argv + ["--force"]) == 0
    assert dm.load_design(path).brand["name"] == "Maison Verre"


def test_main_cli_content_flag(tmp_path):
    out = tmp_path / "brand"
    argv = [
        "--brand",
        str(FIXTURES / "luxury.brand.json"),
        "--out",
        str(out),
        "--content",
        "demo",
    ]
    with contextlib.redirect_stdout(io.StringIO()):
        assert migrate.main(argv) == 0
    doc = dm.load_design(out / "DESIGN.md")
    assert doc.brand["content"] == "demo"
    assert doc.brand["demo"]["Empresa"].strip()
    assert "## Demo" in (out / "DESIGN.md").read_text(encoding="utf-8")


def test_rejects_unknown_content_mode(tmp_path):
    try:
        migrate.migrate(
            FIXTURES / "omnia.brand.json", tmp_path / "brand", content="fiction"
        )
    except ValueError as exc:
        assert "conteúdo" in str(exc).lower() or "content" in str(exc).lower()
    else:
        raise AssertionError("an unknown content mode must fail loudly")
    assert not (tmp_path / "brand" / "DESIGN.md").exists()


def test_main_cli_defaults_to_brand_directory(tmp_path):
    """The documented default is ``--out brand``, never the project root."""

    previous = Path.cwd()
    try:
        os.chdir(tmp_path)
        argv = ["--brand", str(FIXTURES / "luxury.brand.json")]
        with contextlib.redirect_stdout(io.StringIO()):
            assert migrate.main(argv) == 0
    finally:
        os.chdir(previous)
    assert (tmp_path / "brand" / "DESIGN.md").is_file()
    assert not (tmp_path / "DESIGN.md").exists()


def test_fixture_migrations_match_committed_design_md(tmp_path):
    """Every v2 fixture migrates to its committed DESIGN.md carrier state."""

    for name in FIXTURE_NAMES:
        path = migrate.migrate(
            FIXTURES / f"{name}.brand.json", tmp_path / name, content="demo"
        )
        generated = dm.load_design(path)
        committed = dm.load_design(FIXTURES / f"{name}.design.md")

        brand = copy.deepcopy(generated.brand)
        recipes = brand["design"]["composition"].pop("recipes")
        expected = copy.deepcopy(committed.brand)
        expected["design"]["composition"].pop("recipes")
        assert brand == expected, f"{name}: brand fields drifted"

        assert generated.tokens == committed.tokens, f"{name}: tokens drifted"

        source = json.loads(
            (FIXTURES / f"{name}.brand.json").read_text(encoding="utf-8")
        )
        direction = source["design"]["composition"]["direction"]
        assert recipes["onepage"] == DIRECTION_RECIPE[direction]

        assert _without_recipe_rows(path.read_text(encoding="utf-8")) == (
            _without_recipe_rows(
                (FIXTURES / f"{name}.design.md").read_text(encoding="utf-8")
            )
        ), f"{name}: prose/front matter drifted"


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
