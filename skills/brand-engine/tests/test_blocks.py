"""Tests for the block catalog and renderer (brand-engine v0.5).

A page is composed from named blocks. ``render_block`` receives the already
escaped ``mapping`` (page title, purpose and the fixed ``DEMO_*`` tokens) plus
the per-block ``content`` slots from the BRIEF. Every ``{{C_KEY}}`` that has no
content value becomes an empty string and the block's first opening tag carries
``data-scaffold="key1 key2"`` so the checker can fail the unfinished page.
Whitespace-only slots are missing too. ``custom`` is a scaffolded sentinel
wrapper, not a block file.

Run directly with Python (pytest is unavailable in this repo)::

    python3 skills/brand-engine/tests/test_blocks.py
"""

from __future__ import annotations

import json
import re
import sys
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import blocks  # noqa: E402


class _Raised:
    value: BaseException | None = None


@contextmanager
def raises(exc_type: type[BaseException]):
    """Minimal stand-in for ``pytest.raises`` used by the stdlib runner."""

    holder = _Raised()
    try:
        yield holder
    except exc_type as exc:  # noqa: PERF203 - one call per test
        holder.value = exc
    else:
        raise AssertionError(f"expected {exc_type.__name__}")


def base_mapping() -> dict[str, str]:
    """Fixed ``DEMO_*`` tokens a brand supplies; never a ``C_*`` key.

    The mapping mirrors the generator's ``DEMO_*`` names, including the
    Portuguese ``_PERIODO`` suffix used by the metric tokens, the deck tokens
    added by later block tasks and the derived report metadata.
    """

    mapping = {
        "TITLE": "Prumo",
        "PURPOSE": "Despacho sem planilha.",
        "DEMO_PROOF_INTRO": "Números do caso fictício, com base e período.",
        "DEMO_PROOF_SOURCE": (
            "Recorte de demonstração: dados inventados para mostrar o desenho."
        ),
        "DEMO_DECK_CHAPTER": "O caso",
        "DEMO_DECK_CHAPTER_LINE": "O que mudou na operação em três meses.",
        "DEMO_DECK_TITLE": "O tempo de espera caiu sem contratar.",
        "DEMO_DECK_POINT_1_TITLE": "Operação em dois turnos",
        "DEMO_DECK_POINT_1_BODY": "A operação passou a rodar em dois turnos.",
        "DEMO_DECK_POINT_2_TITLE": "Equipe sem crescer",
        "DEMO_DECK_POINT_2_BODY": "A equipe aprendeu a sequência e não cresceu.",
        "DEMO_DECK_POINT_3_TITLE": "Espera medida",
        "DEMO_DECK_POINT_3_BODY": "O tempo passou a ser medido a cada ciclo.",
        "DEMO_DECK_CLOSING_TITLE": "Vamos repetir o turno?",
        "DEMO_DECK_CLOSING_BODY": "Abrir dois turnos e medir a espera.",
        "DEMO_DECK_CONTEXT": "Caso de demonstração · Prumo",
        "DEMO_DECK_PRESENTER": "Equipe de demonstração",
        "DEMO_DECK_NUMBER": "38%",
        "DEMO_DECK_NUMBER_MEANING": "menos tempo na triagem",
        "DEMO_DECK_NUMBER_BASE": "últimos 90 dias · Prumo",
        "DEMO_DECK_CLOSING_CONTACT": "contato@prumo.example.com",
        "DEMO_DECK_MINI_PHRASE": "O tempo caiu sem contratar.",
        "DEMO_DECK_MINI_PAGE": "01 / 06",
        "DEMO_DECK_MINI_SECTION": "O caso",
        "DEMO_REPORT_META": "Últimos 90 dias · demonstração",
    }
    for index in range(1, 5):
        mapping[f"DEMO_METRICA_{index}_LABEL"] = f"Indicador {index}"
        mapping[f"DEMO_METRICA_{index}_BASE"] = f"Base comparativa {index}"
        mapping[f"DEMO_METRICA_{index}_PERIODO"] = "últimos 90 dias"
        mapping[f"DEMO_METRICA_{index}_VALOR"] = f"{index}2%"
    return mapping


# ---------------------------------------------------------------------------
# The five contract tests from the task brief
# ---------------------------------------------------------------------------


def test_render_block_replaces_mapping_and_content():
    html = blocks.render_block(
        "hero-split",
        {"TITLE": "Prumo", "PURPOSE": "Despacho sem planilha."},
        {
            "eyebrow": "Operação",
            "body": "Toda a operação em uma tela.",
            "primary": "Abrir o app",
            "primary_href": "app/index.html",
            "secondary": "Ver o método",
            "secondary_href": "#como-funciona",
        },
    )
    assert "Prumo" in html
    assert "Despacho sem planilha." in html
    assert "Operação" in html
    assert 'href="app/index.html"' in html
    assert 'href="#como-funciona"' in html
    assert 'href="#contato"' not in html
    assert "data-scaffold" not in html


def test_missing_content_marks_scaffold():
    html = blocks.render_block("hero-split", base_mapping(), {})
    assert "data-scaffold=" in html
    assert "body" in html


def test_unknown_block_raises_with_available_names():
    with raises(blocks.BlockError) as err:
        blocks.render_block("does-not-exist", {}, {})
    assert "hero-split" in str(err.value)


def test_custom_block_returns_a_scaffolded_composition_wrapper():
    html = blocks.render_block("custom", {}, {})
    assert "compose" in html.lower()
    assert 'data-block="custom"' in html
    assert 'data-scaffold="custom"' in html


def test_every_block_file_has_a_marker():
    for name in blocks.BLOCK_NAMES:
        html = blocks.block_path(name).read_text()
        assert f"<!-- BLOCK: {name} -->" in html
        assert 'data-block="' in html


# ---------------------------------------------------------------------------
# Engine contract
# ---------------------------------------------------------------------------


def test_custom_is_a_sentinel_not_a_catalog_block():
    assert "custom" not in blocks.BLOCK_NAMES
    html = blocks.render_block("custom", {}, {})
    assert "<!-- compose: custom section -->" in html
    assert 'data-scaffold="custom"' in html


def test_whitespace_only_content_is_missing():
    html = blocks.render_block(
        "deck-quote", base_mapping(), {"quote": " \n\t ", "author": "Prumo"}
    )
    match = re.search(r'data-scaffold="([^"]+)"', html)
    assert match is not None
    assert "quote" in match.group(1).split()
    assert "author" not in match.group(1).split()


def test_literal_placeholders_in_copy_are_not_substituted_twice():
    html = blocks.render_block(
        "hero-split",
        {"TITLE": "Prumo", "PURPOSE": "Despacho sem planilha."},
        {
            "eyebrow": "Operação",
            "body": "Manter {{TITLE}} e {{C_BODY}} literais.",
            "primary": "Abrir o app",
            "primary_href": "app/index.html",
            "secondary": "Ver o método",
            "secondary_href": "#como-funciona",
        },
    )
    assert "Manter {{TITLE}} e {{C_BODY}} literais." in html
    assert html.count("<h1") == 1


def test_content_values_are_html_escaped():
    html = blocks.render_block(
        "hero-split",
        {"TITLE": "Prumo", "PURPOSE": "Despacho sem planilha."},
        {
            "eyebrow": "Operação",
            "body": '<b>toda</b> a operação & "o resto"',
            "primary": "Abrir o app",
            "primary_href": "app/index.html",
            "secondary": "Ver o método",
            "secondary_href": "#como-funciona",
        },
    )
    assert "&lt;b&gt;toda&lt;/b&gt;" in html
    assert "&amp;" in html
    assert "<b>toda</b>" not in html


def test_missing_mapping_value_raises_with_the_missing_key():
    with raises(blocks.BlockError) as err:
        blocks.render_block(
            "hero-split",
            {"TITLE": "Prumo"},
            {
                "eyebrow": "Operação",
                "body": "Toda a operação em uma tela.",
                "primary": "Abrir o app",
                "primary_href": "app/index.html",
                "secondary": "Ver o método",
                "secondary_href": "#como-funciona",
            },
        )
    assert "PURPOSE" in str(err.value)


def test_block_path_rejects_an_unknown_name():
    with raises(blocks.BlockError) as err:
        blocks.block_path("does-not-exist")
    assert "proof" in str(err.value)
    assert "available" in str(err.value).lower()


def test_scaffold_attribute_lists_missing_slots_on_the_first_tag():
    html = blocks.render_block("cta", base_mapping(), {})
    match = re.search(r'<section\b[^>]*\bdata-scaffold="([^"]*)"', html)
    assert match, "the first opening tag must carry data-scaffold"
    assert set(match.group(1).split()) == {"title", "body", "href", "action"}
    assert "{{" not in html
    assert "}}" not in html


def test_render_block_accepts_omitted_content():
    html = blocks.render_block("hero-split", base_mapping())
    assert "data-scaffold=" in html


def test_only_page_owned_blocks_have_an_h1():
    for name in blocks.BLOCK_NAMES:
        html = blocks.render_block(name, base_mapping(), {})
        if name in {"hero-split", "deck-cover", "report-cover"}:
            assert "<h1" in html, name
        else:
            assert "<h1" not in html, name
        assert 'data-block="' in html


def test_block_templates_have_no_bare_hex():
    hex_colour = re.compile(r"#(?:[0-9A-Fa-f]{3,4}|[0-9A-Fa-f]{6}|[0-9A-Fa-f]{8})\b")
    for name in blocks.BLOCK_NAMES:
        text = blocks.block_path(name).read_text()
        assert not hex_colour.search(text), name


# ---------------------------------------------------------------------------
# App and surface blocks (Task 3)
# ---------------------------------------------------------------------------


def test_app_blocks_use_h2_and_data_block():
    for name in ("app-board", "app-detail", "app-schedule", "app-form", "app-states"):
        html = blocks.render_block(name, base_mapping(), {})
        assert 'data-block="' in html
        assert "<h1" not in html
        assert "<h2" in html


def test_app_board_marks_missing_content():
    html = blocks.render_block("app-board", base_mapping(), {})
    assert "data-scaffold" in html


def test_app_states_have_distinct_state_values():
    html = blocks.render_block("app-states", base_mapping(), {})
    states = re.findall(r'data-state="([^"]+)"', html)
    assert set(states) == {"empty", "loading", "error"}


# ---------------------------------------------------------------------------
# Deck, report and social blocks (Task 4)
# ---------------------------------------------------------------------------


def test_deck_blocks_are_slides():
    html = blocks.render_block("deck-cover", base_mapping(), {})
    assert "data-slide" in html
    assert "<h1" in html


def test_report_and_social_blocks_exist():
    for name in ("report-cover", "report-summary", "report-table", "report-chart",
                 "report-findings", "report-recommendations",
                 "social-feed", "social-story", "social-post"):
        assert f'data-block="{name}"' in blocks.render_block(name, base_mapping(), {})


def test_every_deck_block_is_one_slide_and_only_the_cover_has_h1():
    for name in ("deck-cover", "deck-statement", "deck-number",
                 "deck-quote", "deck-closing"):
        html = blocks.render_block(name, base_mapping(), {})
        assert html.count("data-slide") == 1, name
        assert 'data-block="' in html
        if name == "deck-cover":
            assert "<h1" in html
        else:
            assert "<h1" not in html, name
            assert "<h2" in html, name


def test_report_blocks_use_h2_except_the_cover():
    cover = blocks.render_block("report-cover", base_mapping(), {})
    assert "<h1" in cover
    assert "<h2" not in cover
    for name in ("report-summary", "report-table", "report-chart",
                 "report-findings", "report-recommendations"):
        html = blocks.render_block(name, base_mapping(), {})
        assert "<h1" not in html, name
        assert "<h2" in html, name


def test_report_tables_have_caption_and_scoped_headers():
    for name in ("report-table", "report-chart"):
        html = blocks.render_block(name, base_mapping(), {})
        assert "<caption" in html, name
        assert 'scope="col"' in html, name
        assert 'scope="row"' in html, name


def test_report_chart_has_canvas_and_a_fallback_table():
    html = blocks.render_block("report-chart", base_mapping(), {})
    assert "<canvas" in html
    assert "<table" in html


def test_report_chart_initializes_brand_charts_with_json_content_data():
    content = {
        "title": "Registros por semana",
        "body": "A série acompanha a operação.",
        "alt": "Quatro semanas de registros.",
        "caption": "A tabela contém os mesmos dados.",
        "table_caption": "Registros por semana",
    }
    for index, (period, value) in enumerate(
        (("Sem 1", "12"), ("Sem 2", "18"), ("Sem 3", "15"), ("Sem 4", "24")),
        start=1,
    ):
        content[f"row_{index}_period"] = period
        content[f"row_{index}_value"] = value

    html = blocks.render_block("report-chart", base_mapping(), content)
    match = re.search(
        r'<script type="application/json" id="report-chart-data">(.*?)</script>',
        html,
        re.S,
    )
    assert match is not None, "chart config must be JSON-serialized in the block"
    config = json.loads(match.group(1))
    assert config["data"]["labels"] == ["Sem 1", "Sem 2", "Sem 3", "Sem 4"]
    assert config["data"]["datasets"][0]["label"] == "Registros por semana"
    assert config["data"]["datasets"][0]["data"] == [12, 18, 15, 24]
    assert 'document.addEventListener("DOMContentLoaded"' in html
    assert "JSON.parse" in html
    assert 'BrandCharts.create("report-chart-canvas"' in html


def test_social_blocks_use_the_bounded_board_and_render_frames_only():
    for name in ("social-feed", "social-story", "social-post"):
        html = blocks.render_block(name, base_mapping(), {})
        assert 'data-block="' in html
        assert "<h1" not in html, name
        assert "be-container--board" in html, name
        assert "be-social-frame" in html, name
        assert "Exportar" not in html, name
        assert "data-export" not in html, name


def test_deck_report_and_social_blocks_mark_missing_content():
    for name in ("deck-statement", "deck-number", "deck-quote", "deck-closing",
                 "report-summary", "report-table", "report-chart",
                 "report-findings", "report-recommendations",
                 "social-feed", "social-story", "social-post"):
        html = blocks.render_block(name, base_mapping(), {})
        assert "data-scaffold=" in html, name


if __name__ == "__main__":
    failures = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
            except Exception as exc:  # noqa: BLE001 - stdlib runner reports every failure
                failures += 1
                print(f"FAIL {name}: {type(exc).__name__}: {exc}")
            else:
                print(f"PASS {name}")
    raise SystemExit(1 if failures else 0)
