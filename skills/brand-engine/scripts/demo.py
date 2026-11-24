#!/usr/bin/env python3
"""Fictional demo content defaults for brand-engine generated materials.

Demo mode (``Conteúdo | demo``, the default) fills every material with an
invented, niche-flavoured case so the brand can be seen in use instead of a
field of ``[placeholder]``. Everything here is fiction: no real client, person,
award or trademark. Real mode (``Conteúdo | real``) never reads this module and
keeps the v0.3 placeholder contract.

:func:`default_demo` derives a plausible case from the brand's ``name``,
``purpose``, ``persona``, ``territory`` and ``attributes``: a fictional company,
an offer, two people, four measured results, a quote with author, an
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
    "Métrica 4",
    "Depoimento",
    "Autor",
    "Contato",
    "Legal",
    "Imagem 1",
    "Imagem 2",
    "Case",
)

#: Visible labels every demo artifact carries, keyed by brand language.
#:
#: The label follows the brand's ``language`` (BCP-47): pt-BR is the default,
#: en and es are supported. ``DEMO_NOTE`` keeps the pt-BR note for callers that
#: imported it before localization existed.
DEMO_LABELS: dict[str, dict[str, str]] = {
    "pt-BR": {
        "note": "Demonstração · conteúdo fictício",
        "photo_caption": "Imagem de demonstração",
        "photo_alt_suffix": "imagem de demonstração",
        "illustration_caption": "Ilustração de demonstração",
        "illustration_alt_suffix": "ilustração de demonstração",
        "social_image": "Imagem de demonstração",
        "social_image_fallback": "Imagem de demonstração do caso fictício.",
        "social_image_caption": (
            "Imagem de demonstração; troque por foto com direito de uso."
        ),
        "metric_base": "Resultado do período",
        "metric_period": "período de demonstração",
        "city": "Cidade de demonstração",
    },
    "en": {
        "note": "Demo · fictional content",
        "photo_caption": "Demo image",
        "photo_alt_suffix": "demo image",
        "illustration_caption": "Demo illustration",
        "illustration_alt_suffix": "demo illustration",
        "social_image": "Demo image",
        "social_image_fallback": "Demo image from the fictional case.",
        "social_image_caption": "Demo image; replace it with a licensed photo.",
        "metric_base": "Result for the period",
        "metric_period": "demo period",
        "city": "Demo City",
    },
    "es": {
        "note": "Demostración · contenido ficticio",
        "photo_caption": "Imagen de demostración",
        "photo_alt_suffix": "imagen de demostración",
        "illustration_caption": "Ilustración de demostración",
        "illustration_alt_suffix": "ilustración de demostración",
        "social_image": "Imagen de demostración",
        "social_image_fallback": "Imagen de demostración del caso ficticio.",
        "social_image_caption": (
            "Imagen de demostración; sustitúyala por una foto con licencia."
        ),
        "metric_base": "Resultado del período",
        "metric_period": "período de demostración",
        "city": "Ciudad de demostración",
    },
}

#: Visible pt-BR label, kept for backwards compatibility.
DEMO_NOTE = DEMO_LABELS["pt-BR"]["note"]

#: Fictional contact domain and the reserved CNPJ for demo legal data.
CONTACT_DOMAIN = "example.com"
DEMO_CNPJ = "00.000.000/0001-00"


@dataclass(frozen=True)
class _Variant:
    """Alternative content for one niche, chosen deterministically by seed."""

    offer: str
    metrics: tuple[tuple[str, str, str], ...]
    quote: str
    case: str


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
            ("92%", "de pedidos com a massa longa", "no último mês"),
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
            ("4,9", "de avaliação das peças", "de 0 a 5"),
        ),
        quote="Prefiro um cheiro que volta depois do dia a um que grita na hora.",
        images=(
            "Tecido e vidro sobre pedra clara, sombra longa",
            "Bancada de ateliê com amostras e anotações",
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
            ("92%", "de retorno no ciclo", "em 6 meses"),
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
            ("4,7", "de satisfação da turma", "de 0 a 5"),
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
            ("99,9%", "de disponibilidade do painel", "no trimestre"),
        ),
        quote="A gente parou de discutir planilha e passou a olhar o mesmo número.",
        images=(
            "Mãos sobre um caderno ao lado do notebook, luz de janela",
            "Duas pessoas diante de um quadro de tarefas, sem pose",
        ),
        case="{company} levou o atendimento de três planilhas para um fluxo único em seis semanas.",
    ),
    _Niche(
        key="professional",
        keywords=(
            "advocacia",
            "advogado",
            "advogada",
            "direito",
            "jurídico",
            "juridico",
            "consultoria",
            "consultor",
            "consultora",
            "contabilidade",
            "contador",
            "contadora",
            "auditoria",
            "societário",
            "societario",
            "escritório",
            "escritorio",
        ),
        name_format="Sociedade {stem}",
        offer="Assessoria jurídica e societária para empresas em crescimento",
        people=(
            ("Dra. Beatriz Sampaio", "sócia de societário"),
            ("Eduardo Lins", "consultor sênior"),
            ("Marina Cordeiro", "gerente de contratos"),
        ),
        metrics=(
            ("38%", "menos tempo em revisão de contratos", "em 90 dias"),
            ("72", "contratos padronizados", "no primeiro ano"),
            ("4,8", "de satisfação dos clientes", "de 0 a 5"),
            ("5", "dias para o parecer inicial", "em média"),
        ),
        quote="Contrato bom é o que ninguém precisa reler com pressa.",
        images=(
            "Sala de reunião com mesa longa e janela ampla",
            "Pastas e canetas sobre mesa de madeira, luz lateral",
        ),
        case="{company} padronizou os contratos e reduziu a revisão de cada proposta.",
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
            ("7", "oficinas com lista de espera", "na temporada"),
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
        ("87%", "de clientes que indicam", "no ano"),
    ),
    quote="Simplificar o processo foi mais útil do que contratar mais gente.",
    images=(
        "Objetos da marca sobre mesa clara, luz lateral",
        "Equipe em reunião curta, sem pose",
    ),
    case="{company} trocou três ferramentas por um fluxo único de trabalho.",
)

#: Seed-picked alternatives so two brands in the same niche do not read the
#: same. The base :data:`_NICHES` entry is variant zero; these are extras.
_NICHE_VARIANTS: dict[str, tuple[_Variant, ...]] = {
    "food": (
        _Variant(
            offer="Café da manhã com pão de fermentação natural e torra da casa",
            metrics=(
                ("36 h", "de fermentação do pão", "a cada fornada"),
                ("180", "pães por dia", "de terça a domingo"),
                ("7 min", "do pedido ao balcão", "no horário de pico"),
                ("4,8", "de satisfação no balcão", "de 0 a 5"),
            ),
            quote="Pão bom não precisa de discurso; a casca conta.",
            case="{company} passou a assar em dois turnos e zerou a fila da manhã.",
        ),
        _Variant(
            offer="Almoço executivo de cozinha brasileira, servido em 40 minutos",
            metrics=(
                ("40 min", "para o almoço completo", "no salão"),
                ("90", "pratos por dia", "em dias úteis"),
                ("62%", "de clientes que voltam", "no mesmo mês"),
                ("12", "mesas no salão", "no almoço"),
            ),
            quote="Quem almoça rápido também merece comida com nome e origem.",
            case="{company} reduziu a espera do almoço sem encurtar o menu.",
        ),
    ),
    "fashion": (
        _Variant(
            offer="Joias autorais em ouro reaproveitado, feitas sob encomenda",
            metrics=(
                ("5", "peças por semana", "no ateliê"),
                ("30 dias", "do desenho à entrega", "em média"),
                ("88%", "de peças com ouro reaproveitado", "na coleção"),
                ("100%", "de ouro rastreado", "na coleção"),
            ),
            quote="Uma joia boa envelhece junto com quem usa.",
            case="{company} encurtou a produção sob encomenda para 30 dias sem perder o acabamento.",
        ),
        _Variant(
            offer="Roupas de alfaiataria em pequenas séries, com ajuste na própria loja",
            metrics=(
                ("12", "peças por série", "a cada estação"),
                ("3", "provas incluídas", "no ajuste"),
                ("45%", "de recompra", "em um ano"),
                ("4,8", "de ajuste aprovado", "na primeira prova"),
            ),
            quote="Cair bem é mais importante do que parecer novo.",
            case="{company} vendeu a primeira série de alfaiataria sem estoque parado.",
        ),
    ),
    "health": (
        _Variant(
            offer="Acompanhamento nutricional com plano de quatro semanas e retorno incluso",
            metrics=(
                ("4", "semanas por plano", "com dois retornos"),
                ("2,1 kg", "de mudança média", "em 12 semanas"),
                ("81%", "de adesão ao plano", "no primeiro ciclo"),
                ("4,6", "de satisfação no retorno", "de 0 a 5"),
            ),
            quote="Plano que não cabe na rotina não é plano, é promessa.",
            case="{company} aumentou a adesão ao plano com retornos a cada duas semanas.",
        ),
        _Variant(
            offer="Psicoterapia breve em ciclos de oito encontros, presencial ou remoto",
            metrics=(
                ("8", "encontros por ciclo", "de 50 minutos"),
                ("14", "pessoas atendidas por semana", "por profissional"),
                ("4,7", "de satisfação no ciclo", "de 0 a 5"),
                ("94%", "de presença nos encontros", "no ciclo"),
            ),
            quote="Ter um lugar fixo na semana já organiza metade do resto.",
            case="{company} abriu a agenda noturna e reduziu faltas com lembretes semanais.",
        ),
    ),
    "education": (
        _Variant(
            offer="Aulas de idiomas em turmas de seis, com conversação desde a primeira semana",
            metrics=(
                ("6", "alunos por turma", "no máximo"),
                ("2", "encontros por semana", "de 60 minutos"),
                ("78%", "de presença média", "no semestre"),
                ("4,8", "de satisfação das turmas", "de 0 a 5"),
            ),
            quote="Idioma se aprende falando errado cedo, não decorando a regra.",
            case="{company} reduziu as turmas para seis alunos e dobrou a fala por aula.",
        ),
        _Variant(
            offer="Formação curta em gestão de projetos para equipes em transição",
            metrics=(
                ("5", "encontros por formação", "de três horas"),
                ("3", "projetos reais por turma", "como prática"),
                ("84%", "de conclusão", "na última edição"),
                ("4,6", "de avaliação da formação", "de 0 a 5"),
            ),
            quote="Curso que não muda a segunda-feira não mudou nada.",
            case="{company} levou 84% da turma a concluir a formação com projeto aplicado.",
        ),
    ),
    "tech": (
        _Variant(
            offer="Painel único que junta vendas, atendimento e estoque em uma leitura",
            metrics=(
                ("6", "fontes de dados conectadas", "no primeiro mês"),
                ("9 h", "economizadas por semana", "na consolidação"),
                ("1", "painel no lugar de cinco", "para a diretoria"),
                ("99,9%", "de disponibilidade", "no trimestre"),
            ),
            quote="Relatório que ninguém abre não é dado, é arquivo.",
            case="{company} aposentou cinco planilhas e passou a decidir com um painel só.",
        ),
        _Variant(
            offer="Integrações sob medida entre o site, o ERP e o atendimento",
            metrics=(
                ("3", "sistemas integrados", "em seis semanas"),
                ("71%", "menos lançamento manual", "no mês"),
                ("2 min", "para o pedido chegar ao estoque", "na média"),
                ("4,7", "de satisfação do time", "de 0 a 5"),
            ),
            quote="O trabalho repetido some quando o dado anda sozinho.",
            case="{company} cortou o lançamento manual de pedidos em 71% com integrações.",
        ),
    ),
    "professional": (
        _Variant(
            offer="Consultoria de gestão para empresas familiares em processo de sucessão",
            metrics=(
                ("90 dias", "para o diagnóstico", "no primeiro ciclo"),
                ("14", "reuniões com sócios", "no processo"),
                ("3", "acordos escritos", "ao final"),
                ("4,9", "de satisfação dos sócios", "de 0 a 5"),
            ),
            quote="Sucessão começa quando a família aceita escrever o que já combinou.",
            case="{company} levou três acordos de sucessão ao papel em um trimestre.",
        ),
        _Variant(
            offer="Contabilidade consultiva com fechamento mensal comentado",
            metrics=(
                ("5 dias", "para o fechamento mensal", "após o corte"),
                ("100%", "das notas conciliadas", "no mês"),
                ("18%", "de créditos recuperados", "no ano"),
                ("4,7", "de satisfação dos clientes", "de 0 a 5"),
            ),
            quote="Número fechado sem explicação não ajuda a decidir.",
            case="{company} passou a fechar o mês em cinco dias com comentário do contador.",
        ),
    ),
    "culture": (
        _Variant(
            offer="Identidade visual e sinalização para espaços culturais de bairro",
            metrics=(
                ("9", "projetos por ano", "no estúdio"),
                ("3", "bairros atendidos", "na última temporada"),
                ("76%", "de peças reaproveitadas", "entre projetos"),
                ("4,8", "de satisfação do público", "de 0 a 5"),
            ),
            quote="Sinalização boa é a que some e deixa o lugar aparecer.",
            case="{company} assinou a sinalização de três equipamentos culturais em um ano.",
        ),
        _Variant(
            offer="Projetos de reforma urbana em lotes pequenos e terrenos vazios",
            metrics=(
                ("7", "lotes devolvidos ao uso", "em dois anos"),
                ("4", "meses por projeto", "da aprovação à obra"),
                ("2,4 mil", "m² requalificados", "no centro"),
                ("4,6", "de aprovação dos moradores", "de 0 a 5"),
            ),
            quote="Cidade boa é a que aproveita o que já está construído.",
            case="{company} devolveu sete lotes vazios ao uso em dois anos.",
        ),
    ),
    "generic": (
        _Variant(
            offer="Identidade visual e materiais impressos para negócios de bairro",
            metrics=(
                ("6", "semanas por identidade", "do briefing à entrega"),
                ("3", "peças por kit", "cartão, papel e fachada"),
                ("92%", "de projetos aprovados", "na primeira apresentação"),
                ("4,7", "de satisfação do cliente", "de 0 a 5"),
            ),
            quote="Marca pequena também merece decisão de desenho, não só de gosto.",
            case="{company} trocou o material avulso por um kit único em seis semanas.",
        ),
        _Variant(
            offer="Organização de processos e rotina para equipes pequenas",
            metrics=(
                ("5", "processos mapeados", "no primeiro mês"),
                ("23%", "menos tarefas duplicadas", "na rotina"),
                ("4,6", "de satisfação da equipe", "de 0 a 5"),
                ("96%", "de prazos cumpridos", "no trimestre"),
            ),
            quote="Processo claro poupa a reunião que ninguém queria ter.",
            case="{company} mapeou cinco processos e eliminou tarefas duplicadas.",
        ),
    ),
}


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
    if second == first:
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


def demo_language(brand: dict[str, Any] | None) -> str:
    """Return the supported demo-language key for ``brand``.

    The brand language is BCP-47 (``en``, ``en-US``, ``es-MX``...); the demo
    labels ship in pt-BR (default), en and es. Anything else falls back to
    pt-BR, the generator's starter language.
    """

    raw = str((brand or {}).get("language") or "").strip().lower()
    base = raw.split("-", 1)[0]
    return {"pt": "pt-BR", "en": "en", "es": "es"}.get(base, "pt-BR")


def demo_labels(brand: dict[str, Any] | None) -> dict[str, str]:
    """Localized demo note and image captions for ``brand``.

    Every value is a short label used next to the fictional content; the note
    is the visible demo marker text, the others caption the demo image/alt and
    the neutral metric and location fallbacks. The result is a fresh dict, so
    callers may adjust it without mutating the shared table.
    """

    return dict(DEMO_LABELS[demo_language(brand)])


def merge_demo(
    brand: dict[str, Any] | None, rows: dict[str, Any] | None = None
) -> dict[str, str]:
    """Complete demo block: derived defaults overridden by ``rows``.

    Every :data:`DEMO_FIELDS` key is always present. ``rows`` may be partial;
    blank values do not override the derived default, and unknown keys are
    ignored (the ``DESIGN.md`` parser rejects unknown table labels first).

    When ``rows`` overrides ``Empresa``, ``Contato``, ``Legal`` and ``Case`` are
    re-derived unless the rows carry a value different from the derived default;
    ``Autor`` is re-derived when ``Empresa`` or ``Pessoa 1`` is overridden. That
    covers both an absent row and a generated table edited only at ``Empresa`` or
    ``Pessoa 1``, so a demo never pairs one fictional company with another
    company's contact, legal data, attribution or case line.
    """

    brand = brand if isinstance(brand, dict) else {}
    supplied = rows if isinstance(rows, dict) else {}
    defaults = default_demo(brand)
    values = dict(defaults)

    for key in DEMO_FIELDS:
        value = supplied.get(key)
        if value is not None and str(value).strip():
            values[key] = str(value).strip()

    company = values["Empresa"].strip()
    company_changed = bool(str(supplied.get("Empresa") or "").strip())
    person_changed = bool(str(supplied.get("Pessoa 1") or "").strip())

    def unedited(key: str) -> bool:
        supplied_value = str(supplied.get(key) or "").strip()
        return not supplied_value or supplied_value == defaults[key]

    if company_changed:
        # Re-derive absent rows, and also rows still carrying the defaults
        # derived for the previous company (a generated table edited only at
        # `Empresa`). An explicitly different value is kept.
        if unedited("Contato"):
            values["Contato"] = demo_contact(company)
        if unedited("Legal"):
            values["Legal"] = demo_legal(company)
        if unedited("Case"):
            values["Case"] = defaults["Case"].replace(defaults["Empresa"], company)

    if company_changed or person_changed:
        # `Autor` follows both the company and `Pessoa 1`; derive it from the
        # final values so either edit lands in the attribution.
        if unedited("Autor"):
            values["Autor"] = f"{values['Pessoa 1']} · {company}"
    return values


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

    variants = _NICHE_VARIANTS.get(niche.key, ())
    variant = _pick(variants, seed // 3) if variants else None
    offer = variant.offer if variant else niche.offer
    metrics = variant.metrics if variant else niche.metrics
    quote = variant.quote if variant else niche.quote
    case = variant.case if variant else niche.case

    brand_name = str(brand.get("name") or "")
    company = _company(niche, seed, brand_name)
    person1, person2 = _people(niche, seed)

    return {
        "Empresa": company,
        "Oferta": offer,
        "Pessoa 1": f"{person1[0]} · {person1[1]}",
        "Pessoa 2": f"{person2[0]} · {person2[1]}",
        "Métrica 1": " · ".join(metrics[0]),
        "Métrica 2": " · ".join(metrics[1]),
        "Métrica 3": " · ".join(metrics[2]),
        "Métrica 4": " · ".join(metrics[3]),
        "Depoimento": quote,
        "Autor": f"{person1[0]} · {person1[1]} · {company}",
        "Contato": demo_contact(company),
        "Legal": demo_legal(company),
        "Imagem 1": niche.images[0],
        "Imagem 2": niche.images[1],
        "Case": case.format(company=company),
    }
