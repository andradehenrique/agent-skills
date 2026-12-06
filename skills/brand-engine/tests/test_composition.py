"""Tests for the ``BRIEF.md`` composition contract.

Run directly with Python (pytest is unavailable in this repo)::

    python3 skills/brand-engine/tests/test_composition.py

The machine-readable contract lives in the first fenced ```` ```yaml ```` block
of the Markdown. ``content`` is nested per block: ``content[block_name][key]``.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import composition  # noqa: E402

APPLICATION_YAML = """
type: application
pages:
  - role: app
    format: app
    file: app/index.html
    title: Despacho
    nav: Despacho
    blocks: [app-board, app-states]
    interactions: [assign-crew, change-status]
    content:
      app-board:
        title: "Ordens de hoje"
"""

LANDING_YAML = """
type: formats
pages:
  - role: landing
    format: onepage
    file: index.html
    title: Despacho sem planilha
    nav: Início
    blocks: [hero-split, proof]
    content:
      hero-split:
        eyebrow: Operação de campo
      proof:
        title: O dia inteiro em números
"""

SURFACE_YAML = """
type: surface
pages:
  - role: surface
    format: app
    file: app/index.html
    title: Fila do dia
    nav: Fila
    blocks: [app-board]
"""


def write_brief(tmp_path: Path, yaml_text: str, name: str = "BRIEF.md") -> Path:
    """Write a Markdown BRIEF carrying ``yaml_text`` in its YAML fence."""
    path = tmp_path / name
    path.write_text(
        f"# BRIEF\n\n```yaml\n{yaml_text.strip()}\n```\n",
        encoding="utf-8",
    )
    return path


def error_message(path: Path) -> str:
    """Load ``path`` and return the BriefError message it must raise."""
    try:
        composition.load_brief(path)
    except composition.BriefError as exc:
        return str(exc)
    raise AssertionError(f"expected BriefError for {path}")


def page(
    *,
    role: str = "landing",
    fmt: str = "onepage",
    file: str = "index.html",
    title: str = "Início",
    nav: str = "Início",
    extra: str = "",
) -> str:
    return (
        f"  - role: {role}\n"
        f"    format: {fmt}\n"
        f"    file: {file}\n"
        f"    title: {title}\n"
        f"    nav: {nav}\n"
        f"{extra}"
    )


# ---------------------------------------------------------------------------
# Parsing the happy path
# ---------------------------------------------------------------------------


def test_load_brief_parses_application_pages(tmp_path):
    brief = composition.load_brief(write_brief(tmp_path, APPLICATION_YAML))

    assert brief.type == "application"
    assert isinstance(brief.pages, tuple)
    assert len(brief.pages) == 1
    planned = brief.pages[0]
    assert planned.role == "app"
    assert planned.format == "app"
    assert planned.file == "app/index.html"
    assert planned.title == "Despacho"
    assert planned.nav == "Despacho"
    assert planned.blocks == ("app-board", "app-states")
    assert planned.interactions == ("assign-crew", "change-status")
    assert planned.content["app-board"]["title"] == "Ordens de hoje"
    assert planned.recipe is None


def test_load_brief_defaults_blocks_interactions_content_and_recipe(tmp_path):
    path = write_brief(
        tmp_path,
        f"type: formats\npages:\n{page(extra='')}",
    )

    brief = composition.load_brief(path)
    planned = brief.pages[0]

    assert planned.blocks == ()
    assert planned.interactions == ()
    assert planned.content == {}
    assert planned.recipe is None
    assert brief.signature is None


def test_load_brief_reads_recipe_and_plain_content(tmp_path):
    path = write_brief(
        tmp_path,
        "type: formats\n"
        "pages:\n"
        + page(
            extra=(
                "    recipe: editorial\n"
                "    content:\n"
                "      hero-split:\n"
                "        eyebrow: \"Operação de campo\"\n"
                "        body: \"A operação inteira em uma tela.\"\n"
            )
        ),
    )

    planned = composition.load_brief(path).pages[0]

    assert planned.recipe == "editorial"
    assert planned.content["hero-split"] == {
        "eyebrow": "Operação de campo",
        "body": "A operação inteira em uma tela.",
    }


def test_load_brief_reads_the_actual_signature(tmp_path):
    path = write_brief(
        tmp_path,
        'type: formats\nsignature: "Board de quadras <turno> & conflito"\npages:\n'
        + page(),
    )

    brief = composition.load_brief(path)

    assert brief.signature == "Board de quadras <turno> & conflito"


def test_load_brief_rejects_a_blank_signature(tmp_path):
    path = write_brief(
        tmp_path,
        'type: formats\nsignature: "  "\npages:\n' + page(),
    )

    assert "signature" in error_message(path)


def test_load_brief_strips_interaction_names(tmp_path):
    path = write_brief(
        tmp_path,
        "type: application\n"
        "pages:\n"
        + page(
            role="app",
            fmt="app",
            extra='    interactions: [" assign-crew ", "change-status"]\n',
        ),
    )

    planned = composition.load_brief(path).pages[0]

    assert planned.interactions == ("assign-crew", "change-status")


def test_load_brief_rejects_non_list_interactions(tmp_path):
    path = write_brief(
        tmp_path,
        "type: application\npages:\n"
        + page(role="app", fmt="app", extra="    interactions: assign-crew\n"),
    )

    message = error_message(path)

    assert "interactions" in message
    assert "page 1" in message


def test_load_brief_rejects_non_string_interactions(tmp_path):
    path = write_brief(
        tmp_path,
        "type: application\npages:\n"
        + page(
            role="app",
            fmt="app",
            extra="    interactions: [assign-crew, 3]\n",
        ),
    )

    message = error_message(path)

    assert "interactions" in message
    assert "page 1" in message


def test_load_brief_rejects_empty_interaction_names(tmp_path):
    path = write_brief(
        tmp_path,
        "type: application\npages:\n"
        + page(
            role="app",
            fmt="app",
            extra='    interactions: [assign-crew, "  "]\n',
        ),
    )

    message = error_message(path)

    assert "interactions" in message
    assert "page 1" in message


def test_load_brief_rejects_unknown_page_keys(tmp_path):
    path = write_brief(
        tmp_path,
        "type: application\npages:\n"
        + page(role="app", fmt="app", extra="    interaction: [assign-crew]\n"),
    )

    message = error_message(path)

    assert "unknown" in message.lower()
    assert "'interaction'" in message
    assert "interactions" in message
    assert "page 1" in message


# ---------------------------------------------------------------------------
# Document-level validation
# ---------------------------------------------------------------------------


def test_load_brief_rejects_unknown_type(tmp_path):
    message = error_message(
        write_brief(tmp_path, "type: dashboard\npages: []\n")
    )

    assert "type" in message
    assert "dashboard" in message
    assert "application" in message


def test_load_brief_rejects_missing_type(tmp_path):
    message = error_message(write_brief(tmp_path, "pages: []\n"))

    assert "type" in message


def test_load_brief_rejects_empty_pages(tmp_path):
    message = error_message(write_brief(tmp_path, "type: formats\npages: []\n"))

    assert "pages" in message
    assert "empty" in message.lower()


def test_load_brief_rejects_missing_pages(tmp_path):
    message = error_message(write_brief(tmp_path, "type: formats\n"))

    assert "pages" in message


def test_load_brief_rejects_non_list_pages(tmp_path):
    message = error_message(write_brief(tmp_path, "type: formats\npages: index.html\n"))

    assert "pages" in message
    assert "list" in message.lower()


def test_load_brief_rejects_missing_fenced_yaml(tmp_path):
    path = tmp_path / "BRIEF.md"
    path.write_text("# BRIEF\n\nNo machine block here.\n", encoding="utf-8")

    message = error_message(path)

    assert "yaml" in message.lower()


def test_load_brief_rejects_unclosed_fenced_yaml(tmp_path):
    path = tmp_path / "BRIEF.md"
    path.write_text(
        "# BRIEF\n\n```yaml\ntype: formats\npages:\n  - role: landing\n",
        encoding="utf-8",
    )

    message = error_message(path)

    assert "yaml" in message.lower()
    assert "closed" in message.lower()


def test_load_brief_rejects_empty_fenced_yaml(tmp_path):
    path = tmp_path / "BRIEF.md"
    path.write_text("# BRIEF\n\n```yaml\n\n```\n", encoding="utf-8")

    message = error_message(path)

    assert "yaml" in message.lower()
    assert "empty" in message.lower()


def test_load_brief_rejects_invalid_yaml(tmp_path):
    message = error_message(write_brief(tmp_path, "type: formats\npages: [\n"))

    assert "invalid YAML" in message
    assert "line" in message.lower()


def test_load_brief_rejects_non_mapping_yaml(tmp_path):
    message = error_message(write_brief(tmp_path, "- type: formats\n- pages: []\n"))

    assert "mapping" in message.lower()


def test_load_brief_rejects_a_missing_file(tmp_path):
    message = error_message(tmp_path / "missing.md")

    assert "missing.md" in message


# ---------------------------------------------------------------------------
# Page-level validation
# ---------------------------------------------------------------------------


def test_load_brief_rejects_unknown_role(tmp_path):
    path = write_brief(
        tmp_path,
        "type: formats\npages:\n" + page(role="dashboard"),
    )

    message = error_message(path)

    assert "role" in message
    assert "dashboard" in message
    assert "landing" in message


def test_load_brief_rejects_unknown_format(tmp_path):
    path = write_brief(
        tmp_path,
        "type: formats\npages:\n" + page(fmt="email"),
    )

    message = error_message(path)

    assert "format" in message
    assert "email" in message
    assert "onepage" in message


def test_load_brief_rejects_a_page_missing_a_required_key(tmp_path):
    path = write_brief(
        tmp_path,
        "type: formats\npages:\n"
        "  - role: landing\n"
        "    format: onepage\n"
        "    file: index.html\n"
        "    title: Sem nav\n",
    )

    message = error_message(path)

    assert "nav" in message


def test_load_brief_rejects_a_non_mapping_page(tmp_path):
    message = error_message(
        write_brief(tmp_path, "type: formats\npages:\n  - index.html\n")
    )

    assert "mapping" in message.lower()


def test_load_brief_rejects_duplicate_files(tmp_path):
    path = write_brief(
        tmp_path,
        "type: formats\npages:\n"
        + page(title="Primeira")
        + page(title="Segunda"),
    )

    message = error_message(path)

    assert "duplicate" in message.lower()
    assert "index.html" in message


def test_load_brief_rejects_absolute_file(tmp_path):
    path = write_brief(
        tmp_path,
        "type: formats\npages:\n" + page(file="/tmp/index.html"),
    )

    message = error_message(path)

    assert "relative" in message.lower()
    assert "/tmp/index.html" in message


def test_load_brief_rejects_parent_directory_file(tmp_path):
    path = write_brief(
        tmp_path,
        "type: formats\npages:\n" + page(file="../index.html"),
    )

    message = error_message(path)

    assert "relative" in message.lower()
    assert "../index.html" in message


def test_load_brief_rejects_non_normalized_file(tmp_path):
    for bad in ("./index.html", "app/../index.html", "app//index.html"):
        path = write_brief(
            tmp_path,
            "type: formats\npages:\n" + page(file=bad),
            name=f"BRIEF-{bad.replace('/', '-')}.md",
        )

        message = error_message(path)

        assert "normalized" in message.lower(), (bad, message)
        assert bad in message, (bad, message)


def test_load_brief_rejects_flat_content(tmp_path):
    path = write_brief(
        tmp_path,
        "type: application\npages:\n"
        + page(
            role="app",
            fmt="app",
            extra="    content:\n      app-board: \"Ordens de hoje\"\n",
        ),
    )

    message = error_message(path)

    assert "content" in message
    assert "flat" in message.lower()


def test_load_brief_rejects_non_string_content_value(tmp_path):
    path = write_brief(
        tmp_path,
        "type: application\npages:\n"
        + page(
            role="app",
            fmt="app",
            extra="    content:\n      app-board:\n        count: 3\n",
        ),
    )

    message = error_message(path)

    assert "string" in message.lower()


def test_load_brief_rejects_non_mapping_content_block(tmp_path):
    path = write_brief(
        tmp_path,
        "type: application\npages:\n"
        + page(
            role="app",
            fmt="app",
            extra="    content:\n      app-board:\n        - um\n        - dois\n",
        ),
    )

    message = error_message(path)

    assert "content" in message


def test_load_brief_rejects_non_string_blocks(tmp_path):
    path = write_brief(
        tmp_path,
        "type: application\npages:\n"
        + page(role="app", fmt="app", extra="    blocks: [app-board, 3]\n"),
    )

    message = error_message(path)

    assert "blocks" in message


# ---------------------------------------------------------------------------
# Experience-level validation
# ---------------------------------------------------------------------------


def test_load_brief_accepts_a_single_surface_page(tmp_path):
    brief = composition.load_brief(write_brief(tmp_path, SURFACE_YAML))

    assert brief.type == "surface"
    assert brief.pages[0].role == "surface"


def test_load_brief_rejects_surface_with_more_than_one_page(tmp_path):
    path = write_brief(
        tmp_path,
        SURFACE_YAML.strip()
        + "\n"
        + page(
            role="surface",
            fmt="app",
            file="app/fila.html",
            title="Outra tela",
            nav="Outra",
        ),
    )

    message = error_message(path)

    assert "surface" in message
    assert "one" in message.lower()


def test_load_brief_rejects_surface_page_with_another_role(tmp_path):
    path = write_brief(
        tmp_path,
        "type: surface\npages:\n" + page(role="landing"),
    )

    message = error_message(path)

    assert "surface" in message
    assert "role" in message


def test_load_brief_rejects_application_without_an_app_page(tmp_path):
    path = write_brief(
        tmp_path,
        "type: application\npages:\n" + page(role="landing"),
    )

    message = error_message(path)

    assert "application" in message
    assert "app" in message


def test_load_brief_accepts_formats_with_only_a_landing_page(tmp_path):
    brief = composition.load_brief(write_brief(tmp_path, LANDING_YAML))

    assert brief.type == "formats"
    assert [planned.role for planned in brief.pages] == ["landing"]


# ---------------------------------------------------------------------------
# page_for
# ---------------------------------------------------------------------------


def test_page_for_returns_the_exact_page(tmp_path):
    brief = composition.load_brief(write_brief(tmp_path, LANDING_YAML))

    planned = composition.page_for(brief, "index.html")

    assert planned == brief.pages[0]
    assert planned.file == "index.html"


def test_page_for_rejects_unknown_file(tmp_path):
    brief = composition.load_brief(write_brief(tmp_path, LANDING_YAML))

    try:
        composition.page_for(brief, "missing.html")
    except composition.BriefError as exc:
        message = str(exc)
        assert "missing.html" in message
        assert "index.html" in message
    else:
        raise AssertionError("unknown page files must raise BriefError")


# ---------------------------------------------------------------------------
# Template contract
# ---------------------------------------------------------------------------


def test_template_documents_the_contract_and_parses():
    path = ROOT / "assets" / "brief-template.md"
    text = path.read_text(encoding="utf-8")

    assert "```yaml" in text
    for heading in (
        "Público",
        "Jobs",
        "Proposição",
        "Assinatura",
        "Fluxos",
        "Conteúdo",
        "Critérios de aceite",
    ):
        assert f"## {heading}" in text, heading

    brief = composition.load_brief(path)

    assert brief.type == "application"
    assert brief.signature
    assert "dois fluxos reais" in text
    assert "três páginas/views" in text
    assert [planned.file for planned in brief.pages] == [
        "index.html",
        "app/index.html",
    ]
    assert brief.pages[0].interactions == ()
    assert brief.pages[1].interactions == (
        "assign-crew",
        "change-status",
        "filter-turn",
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
