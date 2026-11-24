"""Tests for the canonical ``DESIGN.md`` state parser.

Run directly with Python (pytest is unavailable):

    python3 skills/brand-engine/tests/test_design_md.py
"""

import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import design_md as dm  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "fixtures"
FIXTURE = FIXTURES / "minimal.design.md"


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


def test_missing_content_row_defaults_demo_and_is_reported(tmp_path):
    text = FIXTURE.read_text(encoding="utf-8")
    assert "| Conteúdo |" not in text
    path = tmp_path / "DESIGN.md"
    path.write_text(text, encoding="utf-8")

    doc = dm.load_design(path)
    assert doc.brand["content"] == "demo"
    assert doc.brand["demo"]
    assert dm.content_row_missing(doc)
    assert dm.content_row_missing(doc.meta)
    assert "no `Conteúdo` row; assuming demo" in dm.MISSING_CONTENT_WARNING


def test_metadata_accepts_single_dash_alignment_rows(tmp_path):
    text = FIXTURE.read_text(encoding="utf-8").replace(
        "| Campo | Valor |\n| --- | --- |",
        "| Campo | Valor |\n|-|-|",
        1,
    )
    assert "\n|-|-|" in text
    path = tmp_path / "DESIGN.md"
    path.write_text(text, encoding="utf-8")

    doc = dm.load_design(path)
    assert doc.meta["Propósito"].startswith("Colocar agentes")
    assert doc.meta["Idioma"] == "pt-BR"


def test_malformed_yaml_is_an_actionable_error(tmp_path):
    """A typo must not silently degrade to the dtcg export when PyYAML exists."""

    try:
        import yaml  # noqa: F401, PLC0415
    except ImportError:
        return

    text = FIXTURE.read_text(encoding="utf-8")
    bad = text.replace("name: Agentes", "name: [Agentes", 1)
    path = tmp_path / "DESIGN.md"
    path.write_text(bad, encoding="utf-8")
    try:
        dm.load_design(path)
    except dm.DesignError as exc:
        message = str(exc)
        assert "invalid YAML" in message, message
        assert str(path) in message, message
        assert "line" in message.lower() and "column" in message.lower(), message
    else:
        raise AssertionError("malformed YAML must raise DesignError")


def test_non_mapping_yaml_front_matter_is_rejected(tmp_path):
    try:
        import yaml  # noqa: F401, PLC0415
    except ImportError:
        return

    text = FIXTURE.read_text(encoding="utf-8")
    _, body = text[1:].split("---", 1) if text.startswith("\ufeff") else text.split("---", 1)
    body = body.split("---", 1)[1]
    path = tmp_path / "DESIGN.md"
    path.write_text(f"---\n- um\n- dois\n---\n{body}", encoding="utf-8")
    try:
        dm.load_design(path)
    except dm.DesignError as exc:
        message = str(exc)
        assert "mapping" in message.lower(), message
    else:
        raise AssertionError("a non-mapping front matter must raise DesignError")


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
    # ``## Demo`` is the extension inserted between Overview and Colors.
    assert heads[:4] == ["Overview", "Demo", "Colors", "Typography"]
    # NOTE: `heads` holds section names with the "## " marker stripped, so the
    # two extension headings are checked by name (and as raw "## " lines in the
    # document) rather than as "## Iconography"/"## Recipes" list elements.
    assert "Iconography" in heads and "Recipes" in heads
    assert "## Iconography" in text and "## Recipes" in text
    assert "| Receitas |" in text
    assert "| Conteúdo | demo |" in text and "| Campo | Valor |" in text


def test_apply_compiled_preserves_prose(tmp_path):
    doc = dm.load_design(FIXTURE)
    text = dm.new_design(doc.brand).replace("Frase autoral.", "PROSA PRESERVADA")
    path = tmp_path / "DESIGN.md"
    path.write_text(text, encoding="utf-8")
    updated = dm.apply_compiled(dm.load_design(path), {"colors": {"fg": "#111111"}})
    assert "PROSA PRESERVADA" in updated
    assert 'fg: "#111111"' in updated


# ---------------------------------------------------------------------------
# Task 3c: lossless round-trip (new_design -> write -> load_design)
# ---------------------------------------------------------------------------


def _source_brand(name: str) -> dict:
    """The v2 JSON fixture is the migration input the round-trip must preserve."""
    return json.loads((FIXTURES / f"{name}.brand.json").read_text(encoding="utf-8"))


def _roundtrip(brand: dict, tmp_path: Path) -> dict:
    path = tmp_path / "DESIGN.md"
    dm.write_design(path, dm.new_design(brand), force=True)
    return dm.load_design(path).brand


def test_full_v2_roundtrip(tmp_path):
    for name in ("forno-e-brasa", "luxury", "brutalist", "omnia"):
        source = _source_brand(name)
        loaded = _roundtrip(source, tmp_path)

        assert loaded["voice"] == source["voice"], name

        src_colors = source["design"]["colors"]
        got_colors = loaded["design"]["colors"]
        for role in ("canvas", "surface", "ink", "primary", "accent"):
            for field in ("name", "hex", "note"):
                assert got_colors[role][field] == src_colors[role].get(field, ""), (
                    name, role, field,
                )
        src_support = src_colors.get("support") or []
        got_support = got_colors.get("support") or []
        assert len(got_support) == len(src_support), name
        for got, src in zip(got_support, src_support):
            for field in ("name", "hex", "note"):
                assert got[field] == src.get(field, ""), (name, "support", field)

        for role, default_weight in (("display", 600), ("body", 400)):
            src_spec = source["design"]["type"][role]
            got_spec = loaded["design"]["type"][role]
            assert got_spec["family"] == src_spec["family"], (name, role)
            assert got_spec["weight"] == src_spec.get("weight", default_weight), (name, role)
            assert got_spec["tracking"] == src_spec.get("tracking", "normal"), (name, role)
            assert got_spec["case"] == src_spec.get("case", "none"), (name, role)
            assert got_spec["fallback"] == src_spec.get("fallback", "sans-serif"), (name, role)

        src_grad = source["design"]["theme"]["gradient"]
        got_grad = loaded["design"]["theme"]["gradient"]
        if src_grad is None:
            assert got_grad is None, name
        else:
            palette = {}
            for spec in src_colors.values():
                for item in spec if isinstance(spec, list) else [spec]:
                    palette[item["name"].casefold()] = item["hex"].upper()

            def resolve(ref: str) -> str:
                return ref.upper() if ref.startswith("#") else palette[ref.casefold()]

            assert got_grad is not None, name
            assert got_grad["from"] == resolve(src_grad["from"]), name
            assert got_grad["to"] == resolve(src_grad["to"]), name
            assert got_grad["via"] == (
                resolve(src_grad["via"]) if src_grad.get("via") else None
            ), name
            assert got_grad["angle"] == src_grad.get("angle", 45), name

        # A custom radius object (luxury) survives as rounded step tokens.
        assert loaded["design"]["shape"]["radius"] == source["design"]["shape"]["radius"], name


def test_design_front_matter_omits_non_dimension_letter_spacing():
    """``letterSpacing`` is only written for real dimensions (the linter rule)."""

    brand = _source_brand("omnia")
    brand["design"]["type"]["display"]["tracking"] = "normal"
    brand["design"]["type"]["body"]["tracking"] = "-0.01em"

    fm = dm._design_front_matter(brand)

    assert "letterSpacing" not in fm["typography"]["display"]
    assert fm["typography"]["body"]["letterSpacing"] == "-0.01em"

    # Non-dimensions, unitless nonzero numbers and percentages are all invalid.
    for value in ("none", "", "  ", "1.2", "2", "10%"):
        brand["design"]["type"]["body"]["tracking"] = value
        fm = dm._design_front_matter(brand)
        assert "letterSpacing" not in fm["typography"]["body"], value

    # Bare zero and length units are dimensions and survive.
    for value in ("0", "0px", "-0.01em", "0.02rem"):
        brand["design"]["type"]["body"]["tracking"] = value
        fm = dm._design_front_matter(brand)
        assert fm["typography"]["body"]["letterSpacing"] == value


def test_semicolons_survive_roundtrip(tmp_path):
    """Separators inside list carriers are escaped, not silently split."""

    brand = _source_brand("forno-e-brasa")
    brand["attributes"] = ["claro", "humano; preciso", "pessoas · times"]
    brand["voice"]["principles"] = ["número; com base"]
    brand["voice"]["avoid"] = ["promessa; sem dono"]
    brand["design"]["logo"]["notes"] = "Chama; arco"

    loaded = _roundtrip(brand, tmp_path)

    assert loaded["attributes"] == ["claro", "humano; preciso", "pessoas · times"]
    assert loaded["voice"]["principles"] == ["número; com base"]
    assert loaded["voice"]["avoid"] == ["promessa; sem dono"]
    assert loaded["design"]["logo"]["notes"] == "Chama; arco"


def test_plain_lists_unchanged():
    """The committed fixtures keep their attributes/voice/logo notes intact."""

    for name in ("forno-e-brasa", "luxury", "brutalist", "omnia"):
        source = _source_brand(name)
        loaded = dm.load_design(FIXTURES / f"{name}.design.md").brand
        assert loaded["attributes"] == source["attributes"], name
        assert loaded["voice"]["principles"] == source["voice"]["principles"], name
        assert loaded["voice"]["avoid"] == source["voice"]["avoid"], name
        assert loaded["design"]["logo"]["notes"] == (
            source["design"]["logo"].get("notes") or ""
        ), name


def test_custom_radius_full_and_legacy_type_table(tmp_path):
    # A custom radius ``full`` step survives the round-trip.
    brand = _source_brand("forno-e-brasa")
    brand["design"]["shape"]["radius"] = {"xs": 1, "full": 12}
    loaded = _roundtrip(brand, tmp_path)
    assert loaded["design"]["shape"]["radius"] == {"xs": 1, "full": 12}

    # A legacy 4-column Typography table (no Fallback column) still parses,
    # defaulting the fallback to sans-serif.
    text = dm.new_design(brand)
    text = text.replace(
        "| Papel | Peso | Tracking | Caixa | Fallback |",
        "| Papel | Peso | Tracking | Caixa |",
    ).replace("| --- | --- | --- | --- | --- |", "| --- | --- | --- | --- |")
    text = re.sub(
        r"(\| (?:display|body) \| [^|]+ \| [^|]+ \| [^|]+) \| [^|]+ \|",
        r"\1 |",
        text,
    )
    path = tmp_path / "LEGACY.md"
    path.write_text(text, encoding="utf-8")
    legacy = dm.load_design(path).brand
    for role in ("display", "body"):
        assert legacy["design"]["type"][role]["fallback"] == "sans-serif", role


def test_support_group_roundtrip(tmp_path):
    brand = _source_brand("forno-e-brasa")
    brand["design"]["colors"]["support"].append(
        {"name": "Verde", "hex": "#0E7A4E", "note": "apoio frio"}
    )
    text = dm.new_design(brand)
    # 2+ supports: a grouped map keyed by name slug, never a YAML list.
    assert "support:" in text and "oliva:" in text and "verde:" in text
    support_block = text.split("support:", 1)[1].split("description:", 1)[0]
    assert "- " not in support_block
    loaded = _roundtrip(brand, tmp_path)
    support = loaded["design"]["colors"]["support"]
    assert [(c["name"], c["hex"], c["note"]) for c in support] == [
        ("Oliva", "#5F6B45", "frescor e contraste"),
        ("Verde", "#0E7A4E", "apoio frio"),
    ]

    # One support: a scalar hex, read back as a one-element list.
    single = _source_brand("forno-e-brasa")
    assert 'support: "#5F6B45"' in dm.new_design(single)
    assert _roundtrip(single, tmp_path)["design"]["colors"]["support"] == [
        {"name": "Oliva", "hex": "#5F6B45", "note": "frescor e contraste"}
    ]

    # No support: the key is omitted entirely.
    none = _source_brand("forno-e-brasa")
    none["design"]["colors"].pop("support")
    assert "support:" not in dm.new_design(none)
    assert "support" not in _roundtrip(none, tmp_path)["design"]["colors"]


# ---------------------------------------------------------------------------
# Demo content model: Conteúdo + the ## Demo table (demo default, real mode)
# ---------------------------------------------------------------------------


def test_content_defaults_to_demo_and_fills_the_demo_block():
    brand = dm.load_design(FIXTURE).brand

    assert brand["content"] == "demo"
    assert set(brand["demo"]) == set(dm.DEMO_FIELDS)
    for field in dm.DEMO_FIELDS:
        assert brand["demo"][field].strip(), field
        assert "[placeholder" not in brand["demo"][field].lower(), field


def test_demo_section_sits_between_overview_and_colors():
    text = dm.new_design(dm.load_design(FIXTURE).brand)

    assert "| Conteúdo | demo |" in text
    assert text.index("## Overview") < text.index("## Demo") < text.index("## Colors")
    assert "| Campo | Valor |" in text.split("## Demo", 1)[1].split("## Colors", 1)[0]
    # Four measured results feed the 4-KPI starters.
    assert "| Métrica 4 |" in text


def test_parses_a_custom_demo_table(tmp_path):
    brand = dm.load_design(FIXTURE).brand
    text = re.sub(
        r"(?m)^\| Empresa \|.*$", "| Empresa | Casa Fornalha |", dm.new_design(brand)
    )
    text = re.sub(
        r"(?m)^\| Oferta \|.*$", "| Oferta | Pizza de fermentação longa |", text
    )
    path = tmp_path / "DESIGN.md"
    path.write_text(text, encoding="utf-8")

    loaded = dm.load_design(path)

    assert loaded.brand["content"] == "demo"
    assert loaded.brand["demo"]["Empresa"] == "Casa Fornalha"
    assert loaded.brand["demo"]["Oferta"] == "Pizza de fermentação longa"
    # An overridden company re-derives contact and legal data: no mixing.
    assert loaded.brand["demo"]["Contato"].startswith("contato@casafornalha.")
    assert loaded.brand["demo"]["Legal"].startswith("Casa Fornalha Ltda")
    # Rows the table leaves out keep their derived defaults.
    assert loaded.brand["demo"]["Pessoa 1"]
    assert set(loaded.brand["demo"]) == set(dm.DEMO_FIELDS)


def test_demo_table_roundtrip(tmp_path):
    brand = dm.load_design(FIXTURE).brand
    custom = dict(brand["demo"])
    custom["Empresa"] = "Casa Fornalha"
    custom["Métrica 1"] = "48 h · de fermentação · por lote"
    brand["demo"] = custom

    loaded = _roundtrip(brand, tmp_path)

    assert loaded["content"] == "demo"
    assert loaded["demo"]["Empresa"] == "Casa Fornalha"
    assert loaded["demo"]["Métrica 1"] == "48 h · de fermentação · por lote"
    # The generated table keeps a coherent contact/legal pair for the company.
    assert loaded["demo"]["Contato"].startswith("contato@casafornalha.")
    assert loaded["demo"]["Legal"].startswith("Casa Fornalha Ltda")
    assert set(loaded["demo"]) == set(dm.DEMO_FIELDS)


def test_real_mode_has_no_demo_section(tmp_path):
    brand = dm.load_design(FIXTURE).brand
    brand["content"] = "real"
    brand["demo"] = {}

    text = dm.new_design(brand)
    assert "| Conteúdo | real |" in text
    assert "## Demo" not in text
    assert "| Empresa |" not in text
    # Real mode keeps the v0.3 placeholder contract.
    assert "[placeholder" in text
    # The slot-local removal leaves no run of blank lines behind.
    assert "\n\n\n" not in text

    path = tmp_path / "DESIGN.md"
    path.write_text(text, encoding="utf-8")
    loaded = dm.load_design(path)
    assert loaded.brand["content"] == "real"
    assert loaded.brand["demo"] == {}


def test_normalize_brand_preserves_content_and_demo():
    import build_theme as bt  # noqa: PLC0415 - scripts path is set above

    brand = dm.load_design(FIXTURE).brand
    normalized = bt.normalize_brand(brand)
    assert normalized["content"] == "demo"
    assert normalized["demo"] == brand["demo"]

    brand["content"] = "real"
    brand["demo"] = {}
    normalized = bt.normalize_brand(brand)
    assert normalized["content"] == "real"
    assert normalized["demo"] == {}


def _write_demo_variant(tmp_path, transform):
    """Rewrite only the ``## Demo`` section of a freshly generated document."""

    text = dm.new_design(dm.load_design(FIXTURE).brand)
    start = text.index("## Demo")
    end = text.index("## Colors")
    section = transform(text[start:end])
    path = tmp_path / "DESIGN.md"
    path.write_text(text[:start] + section + text[end:], encoding="utf-8")
    return path


def _assert_design_error(path, *fragments):
    try:
        dm.load_design(path)
    except dm.DesignError as exc:
        message = str(exc)
        for fragment in fragments:
            assert fragment in message, message
    else:
        raise AssertionError(f"expected DesignError for {path}")


def test_demo_table_rejects_a_wrong_second_header(tmp_path):
    path = _write_demo_variant(
        tmp_path, lambda section: section.replace("| Campo | Valor |", "| Campo | Uso |", 1)
    )

    _assert_design_error(path, "Campo | Valor", "Valor", "Uso")


def test_demo_table_rejects_a_headerless_table(tmp_path):
    path = _write_demo_variant(
        tmp_path,
        lambda section: section.replace("| Campo | Valor |\n| --- | --- |\n", "", 1),
    )

    _assert_design_error(path, "second header", "Valor")


def test_demo_table_rejects_unknown_labels(tmp_path):
    path = _write_demo_variant(
        tmp_path,
        lambda section: re.sub(r"(?m)^\| Oferta \|", "| Oferta extra |", section),
    )

    _assert_design_error(path, "Oferta extra", "unknown", "Empresa")


def test_demo_table_rejects_a_header_with_no_field_rows(tmp_path):
    def drop_rows(section):
        lines = [
            line
            for line in section.splitlines()
            if not line.startswith("|")
            or line in ("| Campo | Valor |", "| --- | --- |")
        ]
        return "\n".join(lines) + "\n"

    path = _write_demo_variant(tmp_path, drop_rows)

    _assert_design_error(path, "no recognized field rows")


def test_content_value_defaults_blank_and_accepts_only_demo_or_real():
    assert dm.content_value(None) == "demo"
    assert dm.content_value("  ") == "demo"
    assert dm.content_value("REAL") == "real"
    assert dm.content_value("demo") == "demo"


def test_invalid_content_value_raises_on_load(tmp_path):
    text = dm.new_design(dm.load_design(FIXTURE).brand).replace(
        "| Conteúdo | demo |", "| Conteúdo | híbrido |", 1
    )
    path = tmp_path / "DESIGN.md"
    path.write_text(text, encoding="utf-8")

    _assert_design_error(path, "híbrido", "demo", "real")


def test_invalid_content_value_raises_in_new_design():
    brand = dm.load_design(FIXTURE).brand
    brand["content"] = "híbrido"

    try:
        dm.new_design(brand)
    except dm.DesignError as exc:
        assert "híbrido" in str(exc)
    else:
        raise AssertionError("an invalid Conteúdo value must raise DesignError")


def test_normalize_brand_rederives_demo_for_an_overridden_company():
    import build_theme as bt  # noqa: PLC0415 - scripts path is set above

    brand = dm.load_design(FIXTURE).brand
    brand["demo"] = {"Empresa": "Casa Fornalha"}

    demo = bt.normalize_brand(brand)["demo"]

    assert set(demo) == set(dm.DEMO_FIELDS)
    assert demo["Empresa"] == "Casa Fornalha"
    assert demo["Contato"].startswith("contato@casafornalha.")
    assert demo["Legal"].startswith("Casa Fornalha Ltda")


def test_normalize_brand_discards_a_non_empty_demo_in_real_mode():
    import build_theme as bt  # noqa: PLC0415 - scripts path is set above

    brand = dm.load_design(FIXTURE).brand
    brand["content"] = "real"
    brand["demo"] = {"Empresa": "Casa Fornalha"}

    assert bt.normalize_brand(brand)["demo"] == {}


def test_normalize_brand_rejects_an_invalid_content_value():
    import build_theme as bt  # noqa: PLC0415 - scripts path is set above

    brand = dm.load_design(FIXTURE).brand
    brand["content"] = "híbrido"

    try:
        bt.normalize_brand(brand)
    except dm.DesignError as exc:
        assert "híbrido" in str(exc)
    else:
        raise AssertionError("an invalid Conteúdo value must raise DesignError")


def test_no_json_reads_in_general_helpers():
    """General helpers read DESIGN.md; only named migration fixtures may use JSON.

    A module-level ``*_JSON = FIXTURES / "<name>.brand.json"`` constant is the
    single allowed form: the migration/build tests consume it, and no other
    helper may name a raw brand.json path.
    """

    tests_dir = Path(__file__).resolve().parent
    fixture_constant = re.compile(
        r'^[A-Z][A-Z0-9_]*_JSON = FIXTURES / "[^"]+\.brand\.json"$'
    )
    for name in (
        "test_build_theme.py",
        "test_new_page.py",
        "test_check_page.py",
        "test_skeletons.py",
        "test_smoke.py",
    ):
        source = (tests_dir / name).read_text(encoding="utf-8")
        offenders = [
            line.strip()
            for line in source.splitlines()
            if ".brand.json" in line and not fixture_constant.match(line.strip())
        ]
        assert not offenders, (
            f"{name}: general helpers must read DESIGN.md, not raw brand.json "
            f"(only named migration fixture constants are allowed): {offenders}"
        )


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
