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

#: Independent literal of the canonical Demo keys, so the tuple above cannot
#: drift without a failing test (never derive expectations from the code).
EXPECTED_FIELDS = (
    "Empresa",
    "Oferta",
    "Pessoa 1",
    "Pessoa 2",
    "Métrica 1",
    "Métrica 2",
    "Métrica 3",
    "Métrica 4",
    "Depoimento",
    "Autor",
    "Contato",
    "Legal",
    "Imagem 1",
    "Imagem 2",
    "Case",
)


def _brand(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.brand.json").read_text(encoding="utf-8"))


def test_demo_fields_are_exactly_the_fifteen_canonical_keys():
    assert demo.DEMO_FIELDS == EXPECTED_FIELDS
    assert tuple(demo.default_demo({})) == EXPECTED_FIELDS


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

    for field in ("Métrica 1", "Métrica 2", "Métrica 3", "Métrica 4"):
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

    assert any(
        word in food["Oferta"].lower()
        for word in ("pizza", "pão", "cozinha", "almoço", "forno")
    ), food["Oferta"]
    assert any(
        word in tech["Oferta"].lower()
        for word in ("agente", "plataforma", "painel", "integra", "dados")
    ), tech["Oferta"]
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


def test_demo_labels_follow_the_brand_language():
    assert demo.demo_labels({})["note"] == demo.DEMO_NOTE
    assert demo.demo_labels({"language": "pt-PT"})["note"] == demo.DEMO_NOTE
    assert demo.demo_labels({"language": "en"})["note"] == "Demo · fictional content"
    assert demo.demo_labels({"language": "en-US"})["note"] == "Demo · fictional content"
    assert demo.demo_labels({"language": "es-MX"})["note"] == (
        "Demostración · contenido ficticio"
    )
    assert demo.demo_labels({"language": "fr"})["note"] == demo.DEMO_NOTE

    english = demo.demo_labels({"language": "en"})
    for key in (
        "note",
        "photo_caption",
        "photo_alt_suffix",
        "illustration_caption",
        "illustration_alt_suffix",
        "social_image",
        "social_image_fallback",
        "social_image_caption",
        "metric_base",
        "metric_period",
        "city",
    ):
        assert english[key].strip(), key
    # The result is a copy: callers cannot mutate the shared table.
    english["note"] = "changed"
    assert demo.demo_labels({"language": "en"})["note"] == "Demo · fictional content"



def test_merge_demo_rederives_contact_and_legal_for_an_overridden_company():
    brand = _brand("forno-e-brasa")
    defaults = demo.default_demo(brand)

    values = demo.merge_demo(
        brand, {"Empresa": "Casa Fornalha", "Oferta": "Mesa de bairro"}
    )

    assert set(values) == set(demo.DEMO_FIELDS)
    assert values["Empresa"] == "Casa Fornalha"
    assert values["Oferta"] == "Mesa de bairro"
    assert values["Contato"].startswith("contato@casafornalha.")
    assert values["Legal"].startswith("Casa Fornalha Ltda")
    assert values["Contato"] != defaults["Contato"]
    assert values["Legal"] != defaults["Legal"]


def test_merge_demo_rederives_author_and_case_for_an_overridden_company():
    brand = _brand("forno-e-brasa")
    defaults = demo.default_demo(brand)

    values = demo.merge_demo(brand, {"Empresa": "Casa Fornalha"})

    assert values["Autor"] == f"{values['Pessoa 1']} · Casa Fornalha"
    assert "Casa Fornalha" in values["Case"]
    assert defaults["Empresa"] not in values["Autor"]
    assert defaults["Empresa"] not in values["Case"]
    assert values["Autor"] != defaults["Autor"]
    assert values["Case"] != defaults["Case"]


def test_merge_demo_rederives_author_from_company_and_person():
    brand = _brand("forno-e-brasa")

    values = demo.merge_demo(
        brand, {"Empresa": "Casa Fornalha", "Pessoa 1": "Nina Reis · chef"}
    )

    assert values["Autor"] == "Nina Reis · chef · Casa Fornalha"


def test_merge_demo_rederives_author_from_only_an_overridden_person():
    brand = _brand("forno-e-brasa")
    defaults = demo.default_demo(brand)

    values = demo.merge_demo(brand, {"Pessoa 1": "Nina Reis · chef"})

    assert values["Empresa"] == defaults["Empresa"]
    assert values["Autor"] == f"Nina Reis · chef · {defaults['Empresa']}"
    assert values["Autor"] != defaults["Autor"]


def test_merge_demo_keeps_explicit_author_and_case_rows():
    values = demo.merge_demo(
        {},
        {
            "Empresa": "Casa Fornalha",
            "Autor": "Nina Reis · chef · Outra Casa",
            "Case": "Um caso escrito à mão, com a empresa que eu escolhi.",
        },
    )

    assert values["Autor"] == "Nina Reis · chef · Outra Casa"
    assert values["Case"] == "Um caso escrito à mão, com a empresa que eu escolhi."


def test_merge_demo_keeps_explicit_contact_and_legal_rows():
    values = demo.merge_demo(
        {},
        {
            "Empresa": "Casa Fornalha",
            "Contato": "oi@casafornalha.example.com",
            "Legal": "Casa Fornalha ME",
        },
    )

    assert values["Contato"] == "oi@casafornalha.example.com"
    assert values["Legal"] == "Casa Fornalha ME"


def test_merge_demo_ignores_blank_rows_and_unknown_keys():
    brand = _brand("omnia")

    values = demo.merge_demo(
        brand, {"Empresa": "", "Oferta": "  ", "Desconhecido": "ignorado"}
    )

    assert values == demo.default_demo(brand)


def test_people_guard_keeps_two_distinct_people_when_seed_collides():
    niche = demo._GENERIC

    first, second = demo._people(niche, 6)  # 6 % 3 == 0 and (0+1+6//3) % 3 == 0

    assert first != second
    assert (first, second) == (niche.people[0], niche.people[1])


def test_professional_services_profile_covers_law_and_consulting():
    assert demo._niche("advocacia empresarial e direito societário").key == "professional"
    assert demo._niche("consultoria de gestão para empresas familiares").key == "professional"

    law = demo.default_demo(
        {"name": "Sampaio", "purpose": "Advocacia empresarial e direito societário"}
    )
    assert law["Empresa"].startswith("Sociedade ")
    assert "plataforma" not in law["Oferta"].lower()
    assert "produto digital" not in law["Oferta"].lower()


def test_every_profile_has_two_or_more_short_variants():
    for niche in (*demo._NICHES, demo._GENERIC):
        variants = demo._NICHE_VARIANTS.get(niche.key, ())
        assert len(variants) >= 2, niche.key
        assert len({variant.offer for variant in variants}) == len(variants), niche.key
        for variant in variants:
            assert variant.offer.strip(), niche.key
            assert "\n" not in variant.offer, niche.key
            assert len(variant.offer) <= 140, (niche.key, variant.offer)
            assert variant.case.strip(), niche.key
            assert "\n" not in variant.case, niche.key
            assert len(variant.case) <= 140, (niche.key, variant.case)
            assert len(variant.metrics) == 4, niche.key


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
