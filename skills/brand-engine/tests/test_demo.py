"""Tests for the fictional demo content defaults.

Run directly with Python (pytest is unavailable):

    python3 skills/brand-engine/tests/test_demo.py

The contract: ``default_demo(brand)`` returns every ``DEMO_FIELDS`` key as a
short single-line string, clearly fictional (``example.com`` contact, placeholder
CNPJ, no ``[placeholder]``), deterministic per brand, and niche-flavoured rather
than a fixed blob.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import demo  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _brand(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.brand.json").read_text(encoding="utf-8"))


def test_exact_fields_are_present_and_non_empty():
    values = demo.default_demo(_brand("omnia"))

    assert list(values) == list(demo.DEMO_FIELDS)
    for field in demo.DEMO_FIELDS:
        assert isinstance(values[field], str), field
        assert values[field].strip(), field


def test_values_are_short_single_lines_without_placeholders():
    for name in ("omnia", "forno-e-brasa", "luxury", "brutalist", "rebs"):
        values = demo.default_demo(_brand(name))
        for field, value in values.items():
            assert "\n" not in value, (name, field)
            assert "[placeholder" not in value.lower(), (name, field)
            assert len(value) <= 140, (name, field, value)


def test_contact_and_legal_are_fictional():
    values = demo.default_demo(_brand("omnia"))

    assert "@" in values["Contato"] and "example.com" in values["Contato"]
    assert "00.000.000/0001-00" in values["Legal"]
    assert "CNPJ" in values["Legal"]


def test_metrics_have_value_base_and_period():
    values = demo.default_demo(_brand("omnia"))

    for field in ("Métrica 1", "Métrica 2", "Métrica 3"):
        parts = [part.strip() for part in values[field].split("·")]
        assert len(parts) == 3, (field, values[field])
        assert all(parts), (field, values[field])


def test_people_author_and_images_are_filled():
    values = demo.default_demo(_brand("omnia"))

    for field in ("Pessoa 1", "Pessoa 2", "Autor", "Imagem 1", "Imagem 2", "Case"):
        assert values[field].strip(), field
    assert values["Pessoa 1"] in values["Autor"]
    assert values["Empresa"] in values["Autor"]
    assert "[placeholder" not in values["Imagem 1"].lower()


def test_niche_specific_and_deterministic():
    food = demo.default_demo(_brand("forno-e-brasa"))
    tech = demo.default_demo(_brand("omnia"))

    assert "pizza" in food["Oferta"].lower()
    assert "agente" in tech["Oferta"].lower() or "plataforma" in tech["Oferta"].lower()
    assert food["Empresa"] != tech["Empresa"]
    assert food != tech

    assert demo.default_demo(_brand("omnia")) == tech
    assert demo.default_demo(dict(_brand("omnia"))) == tech


def test_generic_fallback_without_brand_data():
    values = demo.default_demo({})

    assert set(values) == set(demo.DEMO_FIELDS)
    assert values["Empresa"].strip()
    assert "example.com" in values["Contato"]
    for value in values.values():
        assert "[placeholder" not in value.lower()


def test_company_is_not_the_brand_itself():
    for name in ("omnia", "forno-e-brasa", "luxury", "brutalist", "rebs"):
        brand = _brand(name)
        company = demo.default_demo(brand)["Empresa"]
        assert company.casefold() != brand["name"].casefold(), name


def test_contact_and_legal_helpers_follow_the_company():
    assert demo.demo_contact("Norte Labs") == "contato@nortelabs.example.com"
    legal = demo.demo_legal("Norte Labs")
    assert legal.startswith("Norte Labs Ltda")
    assert "00.000.000/0001-00" in legal


def test_demo_note_labels_the_content():
    assert demo.DEMO_NOTE == "Demonstração · conteúdo fictício"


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
