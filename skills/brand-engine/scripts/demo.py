#!/usr/bin/env python3
"""Fictional demo content defaults for brand-engine generated materials.

Demo mode (``Conteúdo | demo``, the default) fills every material with an
invented, niche-flavoured case so the brand can be seen in use instead of a
field of ``[placeholder]``. Everything here is fiction: no real client, person,
award or trademark. Real mode (``Conteúdo | real``) never reads this module and
keeps the v0.3 placeholder contract.

:func:`default_demo` derives a plausible case from the brand's ``name``,
``purpose``, ``persona``, ``territory`` and ``attributes``: a fictional company,
an offer, two people, three measured results, a quote with author, an
``example.com`` contact, the placeholder CNPJ ``00.000.000/0001-00``, two image
subjects and one case line. The agent refines the ``## Demo`` table in phase 2;
the generator only fills it.

Run the tests directly::

    python3 skills/brand-engine/tests/test_demo.py
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Any

#: The exact ``## Demo`` table fields, in canonical write order.
DEMO_FIELDS: tuple[str, ...] = (
    "Empresa",
    "Oferta",
    "Pessoa 1",
    "Pessoa 2",
    "Métrica 1",
    "Métrica 2",
    "Métrica 3",
    "Depoimento",
    "Autor",
    "Contato",
    "Legal",
    "Imagem 1",
    "Imagem 2",
    "Case",
)

#: Visible label every demo artifact carries next to the content.
DEMO_NOTE = "Demonstração · conteúdo fictício"

#: Fictional contact domain and the reserved CNPJ for demo legal data.
CONTACT_DOMAIN = "example.com"
DEMO_CNPJ = "00.000.000/0001-00"


@dataclass(frozen=True)
class _Niche:
    """Content profile for one detectable niche (all strings are fiction)."""

    key: str
    keywords: tuple[str, ...]
    name_format: str
    offer: str
    people: tuple[tuple[str, str], ...]
    metrics: tuple[tuple[str, str, str], ...]
    quote: str
    images: tuple[str, str]
    case: str


# Detection order matters: the first profile with a matching keyword wins, so
# the more specific vocabulary (food, fashion...) comes before the general one.
_NICHES: tuple[_Niche, ...] = (
    _Niche(
        key="food",
        keywords=(
            "pizza",
            "forno",
            "café",
            "cafe",
            "restaurante",
            "comida",
            "padaria",
            "confeitaria",
            "cozinha",
            "menu",
            "massa",
            "cerveja",
        ),
        name_format="Casa {stem}",
        offer="Pizza de fermentação longa assada na lenha, para o jantar de bairro",
        people=(
            ("Rafa Nunes", "sócio e pizzaiolo"),
            ("Bia Salles", "gerente de salão"),
            ("João Peixoto", "chef de produção"),
        ),
        metrics=(
            ("48 h", "de fermentação da massa", "em cada lote"),
            ("120", "pizzas por noite", "no fim de semana"),
            ("18 min", "do pedido à mesa", "na média da casa"),
        ),
        quote="O cliente sente quando a massa descansou o tempo certo; a casa também.",
        images=(
            "Mesa de madeira com pizza recém-saída do forno",
            "Massa aberta com farinha nas mãos, close",
        ),
        case="{company} dobrou os pedidos de sábado sem aumentar a equipe de salão.",
    ),
    _Niche(
        key="fashion",
        keywords=(
            "perfume",
            "moda",
            "joia",
            "ateliê",
            "atelier",
            "luxo",
            "coleção",
            "colecao",
            "costura",
            "fragrância",
            "fragrancia",
            "vidro",
            "ouro",
            "lote",
        ),
        name_format="Atelier {stem}",
        offer="Perfume autoral em lotes pequenos, com memória de vidro e madeira",
        people=(
            ("Inês Valadares", "perfumista"),
            ("Tomás Reis", "sócio fundador"),
            ("Lia Prado", "consultora de coleção"),
        ),
        metrics=(
            ("60", "frascos por lote", "a cada edição"),
            ("3", "edições por ano", "desde a abertura"),
            ("92%", "de recompra entre clientes do clube", "em 12 meses"),
        ),
        quote="Prefiro um cheiro que volta depois do dia a um que grita na hora.",
        images=(
            "Frasco de vidro sobre pedra clara, sombra longa",
            "Bancada de ateliê com frascos e anotações",
        ),
        case="{company} lançou a primeira coleção em lotes pequenos e esgotou em duas semanas.",
    ),
    _Niche(
        key="health",
        keywords=(
            "saúde",
            "saude",
            "clínica",
            "clinica",
            "bem-estar",
            "terapia",
            "fisioterapia",
            "fisioterapeuta",
            "nutrição",
            "nutricao",
            "nutricionista",
            "médico",
            "medico",
            "médica",
            "medica",
            "cuidado",
        ),
        name_format="Clínica {stem}",
        offer="Acompanhamento clínico em ciclos curtos, com plano escrito para casa",
        people=(
            ("Dra. Helena Vasques", "fisioterapeuta"),
            ("Paulo Menezes", "coordenador clínico"),
            ("Sofia Amaral", "nutricionista"),
        ),
        metrics=(
            ("6", "sessões por ciclo", "em média"),
            ("27%", "menos dor relatada", "em 8 semanas"),
            ("4,8", "de satisfação no retorno", "de 0 a 5"),
        ),
        quote="Explicar o plano em uma folha mudou a adesão de quem chega com pressa.",
        images=(
            "Sala clara com maca e planta junto à janela",
            "Profissional ouvindo paciente, enquadramento lateral",
        ),
        case="{company} encurtou a fila de retorno com ciclos de seis sessões.",
    ),
    _Niche(
        key="education",
        keywords=(
            "educação",
            "educacao",
            "escola",
            "curso",
            "ensino",
            "aprendiz",
            "professor",
            "aula",
            "pedagogia",
            "pedagógico",
            "pedagogico",
        ),
        name_format="Escola {stem}",
        offer="Curso noturno de projeto e tecnologia para quem trabalha durante o dia",
        people=(
            ("Clara Bittencourt", "coordenadora pedagógica"),
            ("André Sá", "professor de projeto"),
            ("Nina Correia", "orientadora de turma"),
        ),
        metrics=(
            ("120", "alunos por semestre", "em duas turmas"),
            ("74%", "de conclusão do curso", "na última turma"),
            ("9", "projetos apresentados", "na mostra final"),
        ),
        quote="Quem estuda depois do trabalho precisa de aula que caiba na vida.",
        images=(
            "Mesa com cadernos abertos e lápis, luz da manhã",
            "Roda de estudantes em sala pequena, sem pose",
        ),
        case="{company} abriu uma turma noturna e levou 74% dos alunos até a mostra final.",
    ),
    _Niche(
        key="tech",
        keywords=(
            "ia",
            "inteligência artificial",
            "inteligencia artificial",
            "agente",
            "software",
            "plataforma",
            "produto digital",
            "tecnologia",
            "dados",
            "dev",
            "app",
            "sistema",
            "automação",
            "automacao",
            "engenharia",
            "engenheira",
            "engenheiro",
            "código",
            "codigo",
        ),
        name_format="{stem} Labs",
        offer="Plataforma de agentes para triagem e resposta de operação",
        people=(
            ("Marina Alves", "head de operações"),
            ("Téo Ramos", "product designer"),
            ("Camila Duarte", "analista de dados"),
        ),
        metrics=(
            ("38%", "menos tempo na triagem de pedidos", "em 90 dias"),
            ("4,2×", "mais solicitações resolvidas por pessoa", "por trimestre"),
            ("11 min", "para a primeira resposta ao cliente", "na média semanal"),
        ),
        quote="A gente parou de discutir planilha e passou a olhar o mesmo número.",
        images=(
            "Mãos sobre um caderno ao lado do notebook, luz de janela",
            "Duas pessoas diante de um quadro de tarefas, sem pose",
        ),
        case="{company} levou o atendimento de três planilhas para um fluxo único em seis semanas.",
    ),
    _Niche(
        key="culture",
        keywords=(
            "arquitetura",
            "arquiteto",
            "arquiteta",
            "cultura",
            "cidade",
            "coletivo",
            "arte",
            "museu",
            "bairro",
            "urbano",
            "concreto",
            "exposição",
            "exposicao",
            "design gráfico",
            "design grafico",
        ),
        name_format="Coletivo {stem}",
        offer="Programa de exposições e oficinas abertas no centro da cidade",
        people=(
            ("Caio Bastos", "arquiteto responsável"),
            ("Renata Frota", "produtora cultural"),
            ("Davi Lins", "educador do programa"),
        ),
        metrics=(
            ("14", "oficinas gratuitas", "por semestre"),
            ("2,3 mil", "visitantes por exposição", "na temporada de outono"),
            ("68%", "de público que voltou", "em 6 meses"),
        ),
        quote="A cidade já tem o material; falta só abrir a porta e deixar entrar.",
        images=(
            "Fachada de concreto com sombra dura ao meio-dia",
            "Rua movimentada vista de cima, pessoas em trânsito",
        ),
        case="{company} ocupou um galpão vazio e abriu a programação em três meses.",
    ),
)

#: Generic fallback when no niche keyword matches the brand text.
_GENERIC = _Niche(
    key="generic",
    keywords=(),
    name_format="Estúdio {stem}",
    offer="Produto digital sob medida para rotinas de operação",
    people=(
        ("Marina Alves", "diretora de operações"),
        ("Téo Ramos", "sócio fundador"),
        ("Camila Duarte", "designer de produto"),
    ),
    metrics=(
        ("32%", "menos retrabalho", "em 90 dias"),
        ("3×", "mais entregas por ciclo", "no trimestre"),
        ("4,6", "de satisfação interna", "de 0 a 5"),
    ),
    quote="Simplificar o processo foi mais útil do que contratar mais gente.",
    images=(
        "Objetos da marca sobre mesa clara, luz lateral",
        "Equipe em reunião curta, sem pose",
    ),
    case="{company} trocou três ferramentas por um fluxo único de trabalho.",
)

#: Company stems: plain Portuguese nouns, no real client or trademark.
_STEMS: tuple[str, ...] = (
    "Aurora",
    "Cais",
    "Lume",
    "Norte",
    "Orbe",
    "Vértice",
    "Maré",
    "Sereno",
    "Alvorada",
    "Travessa",
    "Campo",
    "Farol",
)


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def _fold(value: Any) -> str:
    """Fold text for accent/case-insensitive matching, keeping word gaps."""

    text = unicodedata.normalize("NFKD", str(value))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _seed(text: str) -> int:
    """Stable, process-independent seed (no ``hash()`` randomisation)."""

    return sum((index + 1) * ord(char) for index, char in enumerate(text)) or 7


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", _fold(value)) or "marca"


def _pick(items: tuple[Any, ...], seed: int) -> Any:
    return items[seed % len(items)]


def _brand_text(brand: dict[str, Any]) -> str:
    attributes = brand.get("attributes") or []
    if not isinstance(attributes, (list, tuple)):
        attributes = [attributes]
    parts = [brand.get(key) or "" for key in ("name", "purpose", "persona", "territory")]
    parts.extend(str(item) for item in attributes)
    return " ".join(str(part) for part in parts if str(part).strip())


def _niche(text: str) -> _Niche:
    folded = f" {_fold(text)} "
    for niche in _NICHES:
        for keyword in niche.keywords:
            if f" {_fold(keyword)} " in folded:
                return niche
    return _GENERIC


def _company(niche: _Niche, seed: int, brand_name: str) -> str:
    name = niche.name_format.format(stem=_pick(_STEMS, seed))
    if name.casefold() == brand_name.strip().casefold():
        # Never let the demo client be the brand itself.
        name = niche.name_format.format(stem=_pick(_STEMS, seed + 1))
    return name


def _people(niche: _Niche, seed: int) -> tuple[tuple[str, str], tuple[str, str]]:
    count = len(niche.people)
    first = seed % count
    second = (first + 1 + seed // count) % count
    if second == first:  # pragma: no cover - count is always >= 3 here
        second = (first + 1) % count
    return niche.people[first], niche.people[second]


# ---------------------------------------------------------------------------
# Public helpers
# ---------------------------------------------------------------------------


def demo_contact(company: str) -> str:
    """Fictional contact for ``company``, always on the reserved ``example.com``."""

    return f"contato@{_slug(company)}.{CONTACT_DOMAIN}"


def demo_legal(company: str) -> str:
    """Fictional legal line for ``company`` with the reserved demo CNPJ."""

    return f"{company} Ltda · CNPJ {DEMO_CNPJ}"


def default_demo(brand: dict[str, Any] | None) -> dict[str, str]:
    """Return a complete, plausible fictional demo case for ``brand``.

    The result always has every :data:`DEMO_FIELDS` key as a short single-line
    string. It derives the niche from ``name``/``purpose``/``persona``/
    ``territory``/``attributes``, falls back to a generic business, and is
    deterministic for the same brand text (no randomness, no clock).
    """

    brand = brand if isinstance(brand, dict) else {}
    text = _brand_text(brand)
    niche = _niche(text)
    seed = _seed(_fold(text) or str(brand.get("name") or "demo"))

    brand_name = str(brand.get("name") or "")
    company = _company(niche, seed, brand_name)
    person1, person2 = _people(niche, seed)

    return {
        "Empresa": company,
        "Oferta": niche.offer,
        "Pessoa 1": f"{person1[0]} · {person1[1]}",
        "Pessoa 2": f"{person2[0]} · {person2[1]}",
        "Métrica 1": " · ".join(niche.metrics[0]),
        "Métrica 2": " · ".join(niche.metrics[1]),
        "Métrica 3": " · ".join(niche.metrics[2]),
        "Depoimento": niche.quote,
        "Autor": f"{person1[0]} · {person1[1]} · {company}",
        "Contato": demo_contact(company),
        "Legal": demo_legal(company),
        "Imagem 1": niche.images[0],
        "Imagem 2": niche.images[1],
        "Case": niche.case.format(company=company),
    }
