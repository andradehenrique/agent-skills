#!/usr/bin/env python3
"""One-way migration from a legacy ``brand.json`` (schema v2) to ``DESIGN.md``.

Brand Engine v0.4 reads only ``DESIGN.md``. Existing v2 projects keep their
``brand.json``; this script converts it once, seeds the per-format recipe map
from the discovery ``direction`` and never deletes the source file.

The migration is deliberately one-way: there is no dual parser, no
``DESIGN.md`` -> ``brand.json`` export and no re-run once ``DESIGN.md`` exists
(use ``--force`` explicitly to replace it). The canonical state becomes
``out_dir/DESIGN.md``, rendered by :func:`design_md.new_design` from the
v2-shaped dict.

Run it::

    python3 skills/brand-engine/scripts/migrate_brand_json.py \
        --brand brand.json --out brand --content real

Existing v0.3 brands migrate as ``real`` by default: supplied facts enter and
missing facts stay ``[placeholder]``. ``--content demo`` opts into labeled
fictional demo content and a ``## Demo`` table.

Public API::

    migrate(brand_path, out_dir, force=False, content="real") -> Path
    main(argv=None) -> int
    DIRECTION_RECIPE
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import design_md

# Discovery direction -> the onepage layout recipe it implies.
DIRECTION_RECIPE: dict[str, str] = {
    "editorial": "editorial",
    "structured": "launch",
    "poster": "poster",
    "minimal": "showcase",
}

# Every other format keeps its v0.3 starter, so a migrated brand has an
# explicit recipe for each format instead of relying on hidden defaults.
FORMAT_RECIPE: dict[str, str] = {
    "report": "document",
    "manual": "document",
    "brand-kit": "document",
    "app": "app",
    "deck": "poster",
    "social": "poster",
    "blank": "poster",
}

DESIGN_FILE = "DESIGN.md"


def _recipes_for(direction: str) -> dict[str, str]:
    """Seed the ``Receitas`` map from the discovery direction."""

    return {"onepage": DIRECTION_RECIPE[direction], **FORMAT_RECIPE}


def _brand_from_v2(
    data: dict[str, Any], source: Path, content: str = "real"
) -> dict[str, Any]:
    """Build the v2 brand dict that :func:`design_md.new_design` consumes.

    The legacy document already is the v2 shape; the migration drops the
    ``$schema`` pointer (DESIGN.md has no carrier for it), seeds
    ``design.composition.recipes`` from ``direction`` and records the chosen
    ``content`` mode. Existing brands default to ``real``: v0.3 never carried
    fictional content, so the migration must not silently turn it into a demo.
    An explicit v2 recipe map survives (its entries win); ``composition.recipe``
    passes through.
    """

    version = data.get("version")
    if version != 2:
        raise ValueError(
            f"{source}: brand.json version {version!r} cannot be migrated "
            "(only schema version 2 is supported)"
        )

    brand = {key: value for key, value in data.items() if not key.startswith("$")}
    brand["content"] = design_md.content_value(content)

    design = brand.get("design")
    if not isinstance(design, dict):
        raise ValueError(f"{source}: brand.json is missing the 'design' object")

    composition = design.get("composition")
    composition = dict(composition) if isinstance(composition, dict) else {}

    direction = str(composition.get("direction") or "structured").strip().lower()
    if direction not in DIRECTION_RECIPE:
        raise ValueError(
            f"{source}: unknown design.composition.direction {direction!r} "
            f"(choose from {', '.join(DIRECTION_RECIPE)})"
        )
    composition["direction"] = direction

    recipes = _recipes_for(direction)
    explicit = composition.get("recipes")
    if isinstance(explicit, dict):
        recipes.update(
            {str(fmt): str(recipe) for fmt, recipe in explicit.items() if recipe}
        )
    composition["recipes"] = recipes

    brand["design"] = {**design, "composition": composition}
    return brand


def migrate(
    brand_path: str | Path,
    out_dir: str | Path,
    force: bool = False,
    content: str = "real",
) -> Path:
    """Migrate ``brand_path`` into ``out_dir/DESIGN.md`` and return that path.

    ``content`` is ``real`` (the default for existing v0.3 brands: supplied
    facts plus ``[placeholder]``) or ``demo`` (labeled fictional demo content).
    The source JSON is only read, never modified or removed. Raises
    :class:`FileExistsError` when the target exists and ``force`` is false.
    """

    source = Path(brand_path)
    try:
        data = json.loads(source.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ValueError(f"{source}: cannot read brand.json ({exc})") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"{source}: invalid JSON ({exc})") from exc
    if not isinstance(data, dict):
        raise ValueError(f"{source}: brand.json must be a JSON object")

    target = Path(out_dir) / DESIGN_FILE
    if target.exists() and not force:
        raise FileExistsError(
            f"{target}: DESIGN.md already exists; migration is one-way "
            "(pass --force to replace it, or update the existing design instead)"
        )

    text = design_md.new_design(_brand_from_v2(data, source, content))
    return design_md.write_design(target, text, force=force)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Migrate a legacy brand.json (schema v2) to DESIGN.md (one-way)."
    )
    parser.add_argument(
        "--brand",
        help="path to brand.json (default: ./brand.json or ./brand/brand.json)",
    )
    parser.add_argument(
        "--out", default="brand", help="output directory for DESIGN.md (default: brand)"
    )
    parser.add_argument(
        "--force", action="store_true", help="replace an existing DESIGN.md"
    )
    parser.add_argument(
        "--content",
        choices=("demo", "real"),
        default="real",
        help=(
            "content mode for the generated DESIGN.md (default: real; existing "
            "v0.3 brands keep supplied facts and [placeholder])"
        ),
    )
    args = parser.parse_args(argv)

    source = Path(args.brand) if args.brand else design_md.legacy_brand_path()
    if source is None:
        print(
            "No brand.json found. Pass --brand <path> or run from the project "
            "root that holds ./brand.json.",
            file=sys.stderr,
        )
        return 2

    try:
        path = migrate(source, args.out, force=args.force, content=args.content)
    except (ValueError, FileExistsError, OSError) as exc:
        print(f"migrate_brand_json: {exc}", file=sys.stderr)
        return 2

    print(f"wrote {path}; kept source {source}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
