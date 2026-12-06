#!/usr/bin/env python3
"""Brand Engine v2 page generator: one self-contained HTML file per format.

Reads the approved ``DESIGN.md``, reuses the theme builder, and writes a
single-file starter page. Formats and their job:

``manual``     brand manual (the approval artifact and gate)
``onepage``    landing page: hero, proof, reasons, CTA
``deck``       1280x720 container-query slides with keyboard navigation
``report``     long-form report with accessible tables and one chart
``social``     1080x1080 and 1080x1920 HTML mockups (reference, not export)
``app``        application shell: topbar, sidebar, stats, list, states, form
``brand-kit``  living proof of the system plus the mini cases
``blank``      the shell with logo, title and theme toggle

Every page embeds, in this order:

1. a ``<head>`` with the pinned Tailwind CDN, Google Fonts link, generated
   ``theme.css`` (``--b-*`` tokens, optional light/dark), the no-flash theme
   script, and ``tailwind-theme.css`` (semantic utilities);
2. the logo sprite as ``<svg><symbol ...>`` at the very top of ``<body>``;
3. the per-format skeleton.

The composition recipe selected by ``recipes.recipe_for`` (per format, then
brand-wide, then the format default) is marked on
``<body data-recipe="...">`` and gives ``<main>`` its ``be-container--*``
class. It also selects the header, footer and theme-toggle partials from
``assets/partials``. The recipe does not change the skeleton: it changes the
chrome, container and density around it.

Token rules inherited from the theme builder (binding):

- body text uses ``text-fg`` / ``text-fg-muted`` / ``text-link``, never
  ``text-primary``;
- buttons may use ``bg-primary`` + ``text-on-primary`` and
  ``hover:bg-primary-hover``;
- control boundaries use ``border-line-input``; ``border-line`` and
  ``border-line-strong`` are decorative;
- the only gradient is ``bg-grad-brand`` and only when the brand defines one.

External CDNs are conditional:

- Iconify (``<iconify-icon>``) only on formats whose skeletons use it;
- Chart.js only on ``report``, ``app`` and ``brand-kit``, the formats with a
  ``<canvas>``;
- ``placehold.co`` for image placeholders, with the brand colours and a
  ``data-placehold-dark`` variant when the brand has both modes.

Public API::

    new_page(fmt, brand_path, title, out, theme=None, force=False,
             brief=None) -> Path
    render_page(fmt, brand, title, theme=None, sections=None,
                logo_svg=None, logo_mark_svg=None, images=None,
                brief=None) -> str
    render_header(recipe, brand, sections=None, logo_svg=None) -> str
    render_footer(recipe, brand, sections=None, logo_svg=None) -> str
    render_toggle(recipe, brand, placement="header") -> str

``brand`` is the raw dict returned by ``build_theme.load_brand``
(``render_page``), or a ``DESIGN.md`` path (``new_page``). ``new_page`` reads
``logo.svg`` and the optional ``logo-mark.svg`` beside ``DESIGN.md`` and passes
their markup to ``render_page``; a page generated without those files keeps the
placeholder sprite so older brands and tests still render. ``new_page`` also
reads the optional ``assets/images.json`` and passes its remote images to the
manual/kit imagery specimen, keeping pages single-file. ``out`` is either an
``.html`` file path or a directory (the file is then ``<fmt>.html``). Existing
files are never replaced without ``force=True`` (CLI ``--force``).

``restyle(page, brand)`` (CLI ``--restyle``) replaces only the generated
``theme.css``/``tailwind-theme.css`` blocks of an existing page, preserving the
composed body. It is the post-delivery adjustment path; full regeneration still
requires ``--force`` and an explicit user request.

``language`` (BCP-47, default ``pt-BR``) is emitted as the ``<html lang>``
attribute. The skeleton copy is pt-BR; translate it when the brand language is
different.

``theme`` accepts ``light|dark|system|light-only|dark-only``: ``system`` only
when the brand has both modes, ``*-only`` only when that mode exists. ``None``
follows ``design.theme.default``. Single-mode brands are locked and render no
toggle.

``Conteúdo | demo`` (the default) fills every material from the ``## Demo``
block: brand-specific slots are fictional and labeled by a visible, localized
demo note (pt-BR, en, es from :func:`demo.demo_labels`) and
``<body data-content="demo">`` marks the page. Demo images are an inline SVG
(brand colours) for ``abstract``/``illustration`` and a themed ``placehold.co``
for ``photo``. ``Conteúdo | real`` keeps the v0.3 contract: the same slots carry
``[placeholder — …]``, the demo note is absent and ``data-content="real"``.

CLI::

    python3 scripts/new_page.py --brand brand/DESIGN.md --format onepage \
        --title "Forno & Brasa" --out landing.html

Brand discovery follows ``build_theme.resolve_brand_path``:
``--brand`` > ``./brand/DESIGN.md`` > ask the user. A legacy ``brand.json``
raises ``BrandError`` pointing at ``scripts/migrate_brand_json.py``.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import quote_plus

import demo as demo_content
import design_md
import blocks
import composition
from build_theme import (
    BrandError,
    contrast_ratio,
    load_brand,
    normalize_brand,
    render_theme,
    resolve_brand_path,
)
from recipes import (
    CONTAINER,
    DENSITY,
    FOOTER,
    HEADER,
    RECIPES,
    TOGGLE,
    container_class,
    recipe_for,
)

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parent / "assets"
SKELETONS = ASSETS / "skeletons"
SHELLS = ASSETS / "shells"

FORMATS = (
    "manual",
    "onepage",
    "deck",
    "report",
    "social",
    "app",
    "brand-kit",
    "blank",
)

THEMES = ("light", "dark", "system", "light-only", "dark-only")
DEFAULT_THEME_MODES = ("light", "dark")

# Formats whose skeletons actually render ``<iconify-icon>``. Deck and social
# use inline SVG only, so they do not need the ~24KB CDN component.
FORMAT_ICONS = frozenset({"manual", "onepage", "report", "app", "brand-kit"})
# Formats with a <canvas> and a BrandCharts call in the skeleton.
FORMAT_CHARTS = frozenset({"report", "app", "brand-kit"})

TAILWIND_VERSION = "4.3.3"  # pinned @tailwindcss/browser; test before bumping
ICONIFY_VERSION = "3.0.0"  # pinned iconify-icon web component
CHARTJS_VERSION = "4.4.7"  # pinned Chart.js UMD build

# Deterministic opposites for the manual's NÃO SOMOS column. Unknown
# attributes stay an explicit placeholder instead of an invented word.
ANTONYMS = {
    "acolhedor": "distante",
    "afetivo": "impessoal",
    "artesanal": "industrial",
    "classico": "efêmero",
    "clássico": "efêmero",
    "confiavel": "arriscado",
    "confiável": "arriscado",
    "caloroso": "frio",
    "direto": "evasivo",
    "divertido": "sério",
    "elegante": "desleixado",
    "energetico": "apático",
    "energético": "apático",
    "humano": "robótico",
    "jovem": "sisudo",
    "minimalista": "carregado",
    "moderno": "datado",
    "ousado": "tímido",
    "popular": "exclusivo",
    "premium": "barato",
    "robótico": "distante",
    "rustico": "artificial",
    "rústico": "artificial",
    "serio": "leviano",
    "sério": "leviano",
    "simples": "confuso",
    "sofisticado": "popular",
    "sustentavel": "descartável",
    "sustentável": "descartável",
    "tecnico": "vago",
    "técnico": "vago",
    "timido": "exagerado",
    "tímido": "exagerado",
}

DIRECTION_NOTES = {
    "editorial": "manchete grande, coluna de leitura e imagens com respiro",
    "structured": "grid explícito, blocos alinhados e densidade média",
    "poster": "tipografia grande, contraste alto e poucos elementos",
    "minimal": "muito espaço, hierarquia por peso e posição",
}

ROLE_LABELS = {
    "canvas": "fundo",
    "surface": "superfície",
    "ink": "texto",
    "primary": "ação",
    "accent": "destaque",
    "support": "apoio",
}

# Copy for the generic slots inside the skeletons (labels, actions, states,
# dates, table headers). The demo value is plausible fiction covered by the
# visible demo note; the real value is the v0.3 placeholder, so
# ``Conteúdo | real`` keeps its former output. Brand-specific slots use the
# ``## Demo`` block instead (see :func:`_content_mapping`).
CONTENT_COPY: dict[str, tuple[str, str]] = {
    # Chrome and shared components
    "DEMO_FOOTER_PHONE": ("(11) 5555-0102", "[placeholder — telefone]"),
    "DEMO_FOOTER_ADDRESS": (
        "Rua do Mercado, 12 · centro",
        "[placeholder — endereço]",
    ),
    "DEMO_CTA_TITLE": ("Vamos começar?", "[placeholder — chamada final]"),
    "DEMO_CTA_BODY": (
        "Deixe seu contato e receba a próxima etapa.",
        "[placeholder — próximo passo, com dono e prazo.]",
    ),
    "DEMO_UTILITY_LINE": ("v1.0", "[placeholder — ambiente · versão]"),
    "DEMO_ACTION": ("Fale hoje", "[placeholder — ação]"),
    "DEMO_FIELD_LABEL": ("Cliente ou código", "[placeholder — rótulo do campo]"),
    "DEMO_FIELD_HELP": (
        "Use o código do registro ou o nome do cliente.",
        "[placeholder — ajuda curta, sempre visível.]",
    ),
    "DEMO_CALLOUT": (
        "Atendimento das 9h às 18h; o retorno, até 18h30.",
        "[placeholder — contexto que muda a decisão de quem lê.]",
    ),
    "DEMO_STATE_NOTE": (
        "Estado só quando algo muda de verdade.",
        "[placeholder — use estado só quando algo muda.]",
    ),
    "DEMO_EMPTY_BODY": (
        "Crie o primeiro item para ver a lista aqui.",
        "[placeholder — a saída do estado vazio.]",
    ),
    "DEMO_KIT_ITEM_A": ("Plano principal", "[placeholder — item A]"),
    "DEMO_KIT_ITEM_B": ("Serviço principal", "[placeholder — item B]"),
    "DEMO_KIT_STATUS_A": ("Concluído", "[placeholder — status]"),
    "DEMO_KIT_STATUS_B": ("Em andamento", "[placeholder — status]"),
    "DEMO_KIT_VALUE_A": ("36 h", "[00]"),
    "DEMO_KIT_VALUE_B": ("12", "[00]"),
    "DEMO_FEEDBACK_SUCCESS": (
        "Registro confirmado; o andamento começa em seguida.",
        "[placeholder — confirmação com o próximo passo.]",
    ),
    "DEMO_FEEDBACK_WARNING": (
        "O registro fica reservado por 15 minutos.",
        "[placeholder — o risco e como evitá-lo.]",
    ),
    "DEMO_FEEDBACK_DANGER": (
        "Não foi possível salvar; tente de novo.",
        "[placeholder — o que falhou e o que fazer agora.]",
    ),
    "DEMO_FEEDBACK_INFO": (
        "Atendimento das 9h às 18h.",
        "[placeholder — contexto que evita uma dúvida.]",
    ),
    "DEMO_BODY_SAMPLE": (
        "Plano claro, resposta curta e conversa sem pressa: "
        "o texto da marca soa assim.",
        "[placeholder — um parágrafo curto de amostra.]",
    ),
    "DEMO_KIT_REPORT_CAPTION": (
        "Indicadores do caso fictício.",
        "[placeholder — recorte do relatório.]",
    ),
    "DEMO_KIT_CHART_CAPTION": (
        "Fonte fictícia do bloco Demo; a série destacada é a única com peso visual.",
        "[placeholder — fonte e período; a série destacada é a única com peso "
        "visual.]",
    ),
    "DEMO_DECK_MINI_PHRASE": (
        "O tempo caiu sem contratar.",
        "[placeholder — a frase que fica]",
    ),
    "DEMO_DECK_MINI_PAGE": ("01 / 06", "[placeholder — 01 / 00]"),
    "DEMO_DECK_MINI_SECTION": ("O caso", "[placeholder — seção]"),
    "DEMO_MANUAL_RIGHT": (
        "Entregamos no prazo combinado; se o endereço mudar, avisamos antes "
        "da saída.",
        "[placeholder — a mesma informação no tom da marca, com prova.]",
    ),
    "DEMO_MANUAL_WRONG": (
        "A melhor empresa da cidade, com detalhes selecionados e "
        "atendimento diferenciado.",
        "[placeholder — a mesma informação em tom oposto: genérica, sem "
        "ponto de vista e sem prova.]",
    ),
    # onepage
    "DEMO_CTA_PRIMARY": ("Ver a oferta principal", "[placeholder — ação principal]"),
    "DEMO_CTA_SECONDARY": ("Como funciona", "[placeholder — ação secundária]"),
    "DEMO_PROOF_INTRO": (
        "Os números do caso fictício, com base e período em cada cartão.",
        "[placeholder — substitua por números verificados. Nada aqui foi "
        "inventado.]",
    ),
    "DEMO_PROOF_SOURCE": (
        "Recorte de demonstração: dados inventados para mostrar o desenho. "
        "Substitua pelos verificados.",
        "[placeholder — recorte, data da última atualização e fonte dos números.]",
    ),
    "DEMO_HOW_INTRO": (
        "Três decisões do caso fictício, do primeiro contato à entrega.",
        "[placeholder — uma linha explicando o mecanismo, não o benefício.]",
    ),
    "DEMO_REASON_1_TITLE": ("Processo com tempo", "[placeholder — razão 01]"),
    "DEMO_REASON_1_BODY": (
        "Método consistente, sem atalho no processo.",
        "[placeholder — duas linhas de sustentação.]",
    ),
    "DEMO_REASON_2_TITLE": ("Atendimento sem pressa", "[placeholder — razão 02]"),
    "DEMO_REASON_2_BODY": (
        "A equipe conhece a operação e ajusta o ritmo do período.",
        "[placeholder — duas linhas de sustentação.]",
    ),
    "DEMO_REASON_3_TITLE": ("Prova declarada", "[placeholder — razão 03]"),
    "DEMO_REASON_3_BODY": (
        "Cada número do caso traz base e período ao lado.",
        "[placeholder — duas linhas de sustentação.]",
    ),
    "DEMO_FINAL_TITLE": ("Conheça a oferta de hoje", "[placeholder — chamada final]"),
    "DEMO_FINAL_BODY": (
        "Chame a equipe no contato e receba a proposta do dia.",
        "[placeholder — próximo passo, com dono e prazo.]",
    ),
    "DEMO_FINAL_ACTION": ("Falar com a equipe", "[placeholder — ação]"),
    # report
    "DEMO_REPORT_STATUS": (
        "Período encerrado com a meta batida",
        "[placeholder — estado do período]",
    ),
    "DEMO_REPORT_STATUS_NOTE": (
        "O recorte fictício cobre 90 dias e compara a operação com o "
        "trimestre anterior, sem novas contratações.",
        "[placeholder — o que mudou, contra qual base e o que isso permite "
        "concluir.]",
    ),
    "DEMO_REPORT_DATA_INTRO": (
        "Dados fictícios do bloco Demo, coletados na operação; "
        "registros de outro canal ficam fora.",
        "[placeholder — como os dados foram coletados e o que fica de fora.]",
    ),
    "DEMO_REPORT_CAPTION": (
        "Indicadores do caso fictício por período — recorte de demonstração.",
        "Indicadores por período — [placeholder — recorte e fonte].",
    ),
    "DEMO_REPORT_PERIOD": ("90 dias", "[placeholder — período]"),
    "DEMO_REPORT_TREND_1": ("+18%", "[+00%]"),
    "DEMO_REPORT_TREND_2": ("−12%", "[-00%]"),
    "DEMO_REPORT_TREND_3": ("estável", "[00%]"),
    "DEMO_REPORT_TREND_4": ("estável", "[00%]"),
    "DEMO_REPORT_CHART_INTRO": (
        "Registros por semana no caso fictício; a série destaca o período de pico.",
        "[placeholder — o que a série mostra, unidade e recorte.]",
    ),
    "DEMO_REPORT_CHART_ALT": (
        "Série de demonstração: 36, 44, 41 e 52 registros por semana; os "
        "mesmos dados estão na tabela.",
        "[placeholder — série do período; os mesmos dados estão na tabela de "
        "dados.]",
    ),
    "DEMO_REPORT_CHART_CAPTION": (
        "Fonte fictícia do bloco Demo; a tabela acima traz os mesmos valores.",
        "[placeholder — fonte e período; a tabela de dados correspondente "
        "traz os mesmos valores quando preenchida.]",
    ),
    "DEMO_CHART_LABELS": (
        '["Sem 1", "Sem 2", "Sem 3", "Sem 4"]',
        '["[01]", "[02]", "[03]", "[04]"]',
    ),
    "DEMO_CHART_SERIES": ('"Registros por semana"', '"[placeholder — série]"'),
    "DEMO_CHART_DATA": ("[36, 44, 41, 52]", "[0, 0, 0, 0]"),
    "DEMO_FINDING_1": (
        "O turno extra absorveu o pico do período.",
        "[placeholder — o que os dados mostram, em uma frase.]",
    ),
    "DEMO_EVIDENCE_1": (
        "Evidência: tabela de dados · Registros por semana.",
        "Evidência: [placeholder — tabela ou seção].",
    ),
    "DEMO_FINDING_2": (
        "A recompra subiu no trimestre sem aumentar a equipe.",
        "[placeholder — o que os dados mostram, em uma frase.]",
    ),
    "DEMO_EVIDENCE_2": (
        "Evidência: Métrica 4 do bloco Demo.",
        "Evidência: [placeholder — tabela ou seção].",
    ),
    "DEMO_FINDING_3": (
        "O tempo medido a cada ciclo virou rotina da equipe.",
        "[placeholder — o que os dados mostram, em uma frase.]",
    ),
    "DEMO_EVIDENCE_3": (
        "Evidência: resumo executivo e tabela de dados.",
        "Evidência: [placeholder — tabela ou seção].",
    ),
    # app
    "DEMO_APP_AREA": ("Operação", "[placeholder — área]"),
    "DEMO_APP_TITLE": ("Registros do dia", "[placeholder — título da página]"),
    "DEMO_APP_DESCRIPTION": (
        "Acompanhe os registros da operação em um só lugar.",
        "[placeholder — o que esta tela resolve, para quem e com qual recorte.]",
    ),
    "DEMO_APP_LIST_TITLE": ("Registros recentes", "[placeholder — registro]"),
    "DEMO_APP_SEARCH": ("nome ou código", "[placeholder — nome ou código]"),
    "DEMO_APP_STATUS_ALL": ("Todos", "[placeholder — todos]"),
    "DEMO_APP_TABLE_CAPTION": (
        "Registros do dia no caso fictício; o resumo acima usa o mesmo recorte.",
        "[placeholder — recorte e período da lista; a mesma informação "
        "aparece no resumo.]",
    ),
    "DEMO_APP_COL_ITEM": ("Registro", "[placeholder — item]"),
    "DEMO_APP_ROW_1_ITEM": ("Cliente 4 · período", "[placeholder — item 01]"),
    "DEMO_APP_ROW_1_DATE": ("Hoje, 19h20", "[placeholder — data]"),
    "DEMO_APP_ROW_1_VALUE": ("12", "[00]"),
    "DEMO_APP_ROW_2_ITEM": ("Cliente 9 · período", "[placeholder — item 02]"),
    "DEMO_APP_ROW_2_DATE": ("Hoje, 20h05", "[placeholder — data]"),
    "DEMO_APP_ROW_2_VALUE": ("8", "[00]"),
    "DEMO_APP_ROW_3_ITEM": ("Solicitação · período", "[placeholder — item 03]"),
    "DEMO_APP_ROW_3_DATE": ("Ontem, 21h10", "[placeholder — data]"),
    "DEMO_APP_ROW_3_VALUE": ("5", "[00]"),
    "DEMO_APP_EMPTY_BODY": (
        "Crie o primeiro registro para ver a lista aqui.",
        "[placeholder — o que fazer quando a lista está vazia.]",
    ),
    "DEMO_APP_ERROR_TITLE": (
        "Não foi possível carregar os registros.",
        "[placeholder — o que falhou, em uma frase]",
    ),
    "DEMO_APP_ERROR_BODY": (
        "Tente de novo; os registros já salvos continuam na lista.",
        "[placeholder — o que fazer agora; não apague os dados que ainda são "
        "válidos.]",
    ),
    "DEMO_APP_FORM_TITLE": ("Novo registro", "[placeholder — formulário]"),
    "DEMO_APP_FORM_INTRO": (
        "Cria um registro na operação e libera o andamento.",
        "[placeholder — o que este formulário cria ou altera e o que acontece "
        "ao salvar.]",
    ),
    "DEMO_APP_FIELD_A": ("Cliente ou código", "[placeholder — rótulo do campo]"),
    "DEMO_APP_FIELD_B": ("Tipo", "[placeholder — rótulo do campo]"),
    "DEMO_APP_FIELD_C": ("Observação", "[placeholder — rótulo do campo]"),
    "DEMO_APP_HELP_A": (
        "Use o código do registro ou o nome do cliente.",
        "[placeholder — formato esperado.]",
    ),
    "DEMO_APP_HELP_B": (
        "Presencial, remoto ou digital.",
        "[placeholder — como escolher entre as opções.]",
    ),
    "DEMO_APP_HELP_C": (
        "Observações e ajustes, em uma linha.",
        "[placeholder — o que evitar e por quê.]",
    ),
    "DEMO_APP_OPTION_A": ("Presencial", "[placeholder — opção]"),
    "DEMO_APP_OPTION_B": ("Digital", "[placeholder — opção]"),
    "DEMO_APP_CHART_TITLE": ("Registros por dia", "[placeholder — tendência]"),
    "DEMO_APP_CHART_INTRO": (
        "Últimos sete dias do caso fictício; a série destaca o período de pico.",
        "[placeholder — unidade, recorte e o que a série destaca.]",
    ),
    "DEMO_APP_CHART_ALT": (
        "Série de demonstração: 36, 44, 41 e 52 registros; os mesmos valores "
        "estão na tabela de registros.",
        "[placeholder — série do período; os mesmos valores estão na tabela "
        "de registros.]",
    ),
    "DEMO_APP_CHART_CAPTION": (
        "Fonte fictícia do bloco Demo.",
        "[placeholder — fonte e período.]",
    ),
    "DEMO_APP_ACCOUNT_TITLE": ("Conta", "[placeholder — conta]"),
    "DEMO_APP_ACCOUNT_BODY": (
        "Dados da equipe, preferências de aviso e saída da conta.",
        "[placeholder — dados da conta, preferências e saída.]",
    ),
    "DEMO_APP_MODAL_TITLE": ("Novo registro", "[placeholder — título do modal]"),
    "DEMO_APP_MODAL_BODY": (
        "Abre o formulário com os campos vazios e salva ao confirmar.",
        "[placeholder — o que esta ação faz e o que muda depois.]",
    ),
    "DEMO_APP_MODAL_FIELD": ("Cliente ou código", "[placeholder — rótulo do campo]"),
    # deck
    "DEMO_DECK_CHAPTER": ("O caso", "[placeholder — nome do capítulo]"),
    "DEMO_DECK_CHAPTER_LINE": (
        "O que mudou na operação em três meses.",
        "[placeholder — uma linha sobre o que vem.]",
    ),
    "DEMO_DECK_TITLE": (
        "O tempo de espera caiu sem contratar.",
        "[placeholder — título que afirma algo]",
    ),
    "DEMO_DECK_POINT_1_TITLE": (
        "Operação em dois turnos",
        "[placeholder — ponto curto]",
    ),
    "DEMO_DECK_POINT_1_BODY": (
        "A operação passou a rodar em dois turnos no período de pico.",
        "[placeholder — duas linhas no máximo.]",
    ),
    "DEMO_DECK_POINT_2_TITLE": (
        "Equipe sem crescer",
        "[placeholder — ponto curto]",
    ),
    "DEMO_DECK_POINT_2_BODY": (
        "A equipe aprendeu a sequência e não cresceu.",
        "[placeholder — duas linhas no máximo.]",
    ),
    "DEMO_DECK_POINT_3_TITLE": (
        "Espera medida",
        "[placeholder — ponto curto]",
    ),
    "DEMO_DECK_POINT_3_BODY": (
        "O tempo do início à entrega passou a ser medido a cada ciclo.",
        "[placeholder — duas linhas no máximo.]",
    ),
    "DEMO_DECK_CLOSING_TITLE": (
        "Vamos repetir o turno?",
        "[placeholder — próximo passo]",
    ),
    "DEMO_DECK_CLOSING_BODY": (
        "Abrir dois turnos no período de pico e medir a espera.",
        "[placeholder — uma ação concreta, com dono e prazo.]",
    ),
    # social
    "DEMO_SOCIAL_OBJECTIVE": (
        "Post de demonstração: apresentar a oferta do dia e pedir o contato "
        "no direct.",
        "[placeholder — objetivo do post e CTA.]",
    ),
    "DEMO_SOCIAL_ACTION": ("Fale hoje", "[placeholder — ação]"),
    "DEMO_SOCIAL_STORY_OBJECTIVE": (
        "Três telas: a oferta, o processo e o contato.",
        "[placeholder — sequência de 1–3 telas e o que cada uma pede.]",
    ),
    "DEMO_SOCIAL_STEP": ("01/03", "[placeholder — 01/03]"),
    "DEMO_SOCIAL_IDEA": (
        "O processo começa antes do primeiro contato.",
        "[placeholder — uma ideia por tela.]",
    ),
    "DEMO_SOCIAL_SWIPE": ("Arraste para cima", "[placeholder — arraste para cima]"),
    "DEMO_SOCIAL_LINK": (
        "Fale no link da bio · hoje até 15h",
        "[placeholder — link ou cupom com validade]",
    ),
    "DEMO_SOCIAL_IMAGE_CAPTION": (
        "Imagem de demonstração; troque por foto com direito de uso.",
        "[placeholder — troque por foto ou ilustração com direito de uso; a "
        "nota de entrega lista os placeholders.]",
    ),
    "DEMO_SOCIAL_FOOTNOTE": (
        "Textos, oferta e validade são fictícios: substitua antes de publicar.",
        "[placeholder — textos, oferta e validade precisam de fonte real "
        "antes de publicar.]",
    ),
    # brand-kit
}

THEME_JS = """(function () {
  var root = document.documentElement;
  var KEY = "be-theme";
  var lock = root.getAttribute("data-theme-lock");
  function stored() { try { return localStorage.getItem(KEY); } catch (e) { return null; } }
  function save(v) { try { localStorage.setItem(KEY, v); } catch (e) {} }
  function initial() {
    if (lock === "light" || lock === "dark") return lock;
    var s = stored();
    if (s === "light" || s === "dark") return s;
    var d = root.getAttribute("data-theme-default") || "light";
    if (d === "system") return matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
    return d === "dark" ? "dark" : "light";
  }
  function swapPlaceholders(t) {
    var imgs = document.querySelectorAll("img[data-placehold-dark]");
    for (var j = 0; j < imgs.length; j++) {
      var img = imgs[j];
      if (!img.getAttribute("data-placehold-light")) {
        img.setAttribute("data-placehold-light", img.getAttribute("src") || "");
      }
      var next = t === "dark"
        ? img.getAttribute("data-placehold-dark")
        : img.getAttribute("data-placehold-light");
      if (next) img.setAttribute("src", next);
    }
  }
  function apply(t) {
    root.setAttribute("data-theme", t);
    var btns = document.querySelectorAll("[data-theme-toggle]");
    for (var i = 0; i < btns.length; i++) {
      btns[i].setAttribute("aria-pressed", t === "dark" ? "true" : "false");
      btns[i].setAttribute("aria-label", "Alternar tema claro/escuro");
      btns[i].setAttribute("title", "Alternar tema claro/escuro");
    }
    swapPlaceholders(t);
  }
  apply(initial());
  window.beToggleTheme = function () {
    if (lock) return;
    var next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
    apply(next); save(next);
  };
  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest("[data-theme-toggle]");
    if (b) { e.preventDefault(); window.beToggleTheme(); }
  });
  document.addEventListener("DOMContentLoaded", function () { apply(root.getAttribute("data-theme")); });
  var before;
  addEventListener("beforeprint", function () { before = root.getAttribute("data-theme"); root.setAttribute("data-theme", "light"); });
  addEventListener("afterprint", function () { if (before) root.setAttribute("data-theme", before); });
})();"""

DECK_JS = """(function () {
  var root = document.documentElement;
  var W = 1280, H = 720, BAR = 56;
  var slides = [].slice.call(document.querySelectorAll("[data-slide]"));
  if (!slides.length) return;
  var i = 0;
  slides.forEach(function (s, n) {
    s.setAttribute("role", "group");
    s.setAttribute("aria-roledescription", "slide");
    var base = s.getAttribute("aria-label") || ("Slide " + (n + 1));
    s.setAttribute("aria-label", (n + 1) + " de " + slides.length + ": " + base);
  });
  var counter = document.querySelector("[data-deck-counter]");
  var bar = document.querySelector("[data-deck-progress] .be-progress");

  function mode() {
    var m = innerWidth >= 900 && innerWidth > innerHeight ? "present" : "scroll";
    if (root.getAttribute("data-deck-mode") !== m) root.setAttribute("data-deck-mode", m);
    return m;
  }
  function scale() {
    var s = Math.min(innerWidth / W, (innerHeight - BAR) / H) * 0.96;
    root.style.setProperty("--be-scale", s.toFixed(4));
  }
  function checkOverflow() {
    if (root.getAttribute("data-deck-mode") !== "present") return;
    slides.forEach(function (s, n) {
      var over = s.scrollHeight > H + 1 || s.scrollWidth > W + 1;
      if (over) { s.setAttribute("data-overflow", ""); console.warn("[brand-engine] slide " + (n + 1) + " estourou 1280x720"); }
      else s.removeAttribute("data-overflow");
    });
  }
  function go(n, fromHash) {
    i = Math.max(0, Math.min(slides.length - 1, n));
    slides.forEach(function (s, k) {
      s.setAttribute("aria-current", k === i ? "true" : "false");
      if (root.getAttribute("data-deck-mode") === "present") s.setAttribute("aria-hidden", k === i ? "false" : "true");
      else s.removeAttribute("aria-hidden");
    });
    if (counter) counter.textContent = (i + 1) + " / " + slides.length;
    if (bar) bar.style.width = ((i + 1) / slides.length * 100) + "%";
    if (!fromHash) { try { history.replaceState(null, "", "#" + (i + 1)); } catch (e) {} }
  }
  function layout() { var m = mode(); if (m === "present") scale(); go(i, true); checkOverflow(); }

  addEventListener("resize", layout);
  addEventListener("hashchange", function () { go((parseInt(location.hash.slice(1), 10) || 1) - 1, true); });
  document.addEventListener("keydown", function (e) {
    if (e.target.closest && e.target.closest("input, textarea, select, [contenteditable]")) return;
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    var present = root.getAttribute("data-deck-mode") === "present";
    var k = e.key;
    if (present && (k === "ArrowRight" || k === "PageDown" || k === " ")) { e.preventDefault(); go(i + 1); }
    else if (present && (k === "ArrowLeft" || k === "PageUp")) { e.preventDefault(); go(i - 1); }
    else if (present && k === "Home") go(0);
    else if (present && k === "End") go(slides.length - 1);
    else if (k === "t" || k === "T") window.beToggleTheme && window.beToggleTheme();
    else if ((k === "f" || k === "F") && document.fullscreenEnabled) {
      document.fullscreenElement ? document.exitFullscreen() : root.requestFullscreen();
    }
  });
  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest("[data-deck-prev],[data-deck-next]");
    if (!b) return;
    go(i + (b.hasAttribute("data-deck-next") ? 1 : -1));
  });
  var x0 = null;
  document.addEventListener("touchstart", function (e) { x0 = e.touches[0].clientX; }, { passive: true });
  document.addEventListener("touchend", function (e) {
    if (x0 === null || root.getAttribute("data-deck-mode") !== "present") return;
    var dx = e.changedTouches[0].clientX - x0; x0 = null;
    if (Math.abs(dx) > 50) go(i + (dx < 0 ? 1 : -1));
  }, { passive: true });

  i = (parseInt(location.hash.slice(1), 10) || 1) - 1;
  layout();
  addEventListener("load", function () { setTimeout(checkOverflow, 300); });
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(function () { setTimeout(checkOverflow, 300); });
})();"""

ICON_MOON = (
    '<svg class="be-icon-moon size-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M20.985 12.486a9 9 0 1 1-9.473-9.472c.405-.022.617.46.402.803a6 6 0 0 0 8.268 8.268c.344-.215.825-.004.803.401"/>'
    "</svg>"
)
ICON_SUN = (
    '<svg class="be-icon-sun size-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/>'
    "</svg>"
)


# Placeholder mark, used only when the brand folder has no logo.svg yet. The
# approved logo is read from disk next to DESIGN.md and inlined into every page.
PLACEHOLDER_MARK = (
    '<path d="M4 28V14a12 12 0 0 1 24 0v14h-7V14a5 5 0 0 0-10 0v14H4Z"/>'
    '<circle cx="16" cy="23" r="2.5"/>'
)

_SVG_RE = re.compile(r"<svg\b([^>]*)>(.*?)</svg>", re.I | re.S)


def _sprite(mark_inner: str) -> str:
    """The single-file logo sprite, always the first element inside <body>."""

    return (
        '<div hidden aria-hidden="true" data-logo-sprite>'
        '<svg><symbol id="be-mark" viewBox="0 0 32 32">'
        f"{mark_inner}</symbol></svg>"
        "</div>"
    )


def _svg_parts(source: str | None) -> tuple[str, str] | None:
    """Root attributes and inner markup of an SVG file, with scripts removed."""

    if not source:
        return None
    match = _SVG_RE.search(source)
    if match is None:
        return None
    attrs, inner = match.group(1), match.group(2)
    inner = re.sub(r"<script\b.*?</script>", "", inner, flags=re.I | re.S)
    inner = re.sub(r"<style\b.*?</style>", "", inner, flags=re.I | re.S)
    inner = re.sub(r"<title\b.*?</title>", "", inner, flags=re.I | re.S)
    inner = re.sub(r"\s+id\s*=\s*(?:\"[^\"]*\"|'[^']*')", "", inner, flags=re.I)
    inner = re.sub(
        r"\son\w+\s*=\s*(?:\"[^\"]*\"|'[^']*')", "", inner, flags=re.I
    )
    return attrs, inner


def _inline_logo(source: str | None, css_class: str) -> str:
    """Inline the approved SVG so it inherits the page's currentColor."""

    parts = _svg_parts(source)
    if parts is None:
        return ""
    attrs, inner = parts
    if not inner.strip():
        return ""
    if re.search(r"\bviewBox\s*=", attrs, re.I):
        attrs = re.sub(
            r"\s(?:width|height)\s*=\s*(?:\"[^\"]*\"|'[^']*')",
            "",
            attrs,
            flags=re.I,
        )
    attrs = re.sub(
        r"\s(?:id|class|role|aria-label|aria-labelledby|aria-hidden|focusable)"
        r"\s*=\s*(?:\"[^\"]*\"|'[^']*')",
        "",
        attrs,
        flags=re.I,
    )
    attrs = attrs.strip()
    prefix = f" {attrs}" if attrs else ""
    return (
        f'<svg{prefix} class="{css_class}" aria-hidden="true" '
        f'focusable="false">{inner}</svg>'
    )


def _logo_with_size(logo: str, pixels: int) -> str:
    return logo.replace(
        'class="be-logo"',
        f'class="be-logo" style="height:{pixels}px;width:auto"',
        1,
    )


def _brand_lockup(name: str, logo: str) -> str:
    return (
        f'<span class="be-brand" role="img" aria-label="{_esc(name)}">'
        f"{logo}</span>"
    )


def _read_text_if_exists(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return None


def _brand_logo_assets(brand_path: str | Path) -> tuple[str | None, str | None]:
    """Read ``logo.svg`` and optional ``logo-mark.svg`` beside DESIGN.md."""

    base = Path(brand_path).expanduser().parent
    full = _read_text_if_exists(base / "logo.svg")
    mark = _read_text_if_exists(base / "logo-mark.svg")
    return (
        full if full and "<svg" in full.lower() else None,
        mark if mark and "<svg" in mark.lower() else None,
    )


def _remote_image_src(value: object) -> str:
    src = str(value or "").strip()
    return src if src.startswith(("https://", "http://", "data:image/")) else ""


def _brand_image_assets(brand_path: str | Path) -> dict[str, dict[str, str]]:
    """Optional ``brand/assets/images.json`` for real demo photography.

    The file keeps the single-file contract: ``src`` must be a remote URL or a
    data URI, never a local path the browser would fetch from disk. The manual
    and brand-kit use ``image-1`` and ``image-2`` for their image specimen.
    """

    path = Path(brand_path).expanduser().parent / "assets" / "images.json"
    raw = _read_text_if_exists(path)
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    images: dict[str, dict[str, str]] = {}
    for key in ("image-1", "image-2"):
        value = data.get(key)
        if isinstance(value, str):
            value = {"src": value}
        if not isinstance(value, dict):
            continue
        src = _remote_image_src(value.get("src"))
        if not src:
            continue
        images[key] = {
            "src": src,
            "alt": str(value.get("alt") or "").strip(),
            "caption": str(value.get("caption") or "").strip(),
            "credit": str(value.get("credit") or "").strip(),
            "width": str(value.get("width") or "").strip(),
            "height": str(value.get("height") or "").strip(),
        }
    return images

_ICONS_CACHE: dict | None = None


def _esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def _inline_script(text: str) -> str:
    """Make ``text`` safe to inline inside a ``<script>`` element.

    Only a closing tag can terminate the element early; the escaped form is a
    valid JavaScript string/comment sequence and keeps the helper intact.
    """

    return re.sub(r"</script", r"<\\/script", text, flags=re.I)


def _strip_css_comments(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def _read(rel: str) -> str:
    return (ASSETS / rel).read_text(encoding="utf-8")


def _iconify_script() -> str:
    return (
        f'<script src="https://cdn.jsdelivr.net/npm/iconify-icon@{ICONIFY_VERSION}'
        '/dist/iconify-icon.min.js"></script>'
    )


def _chart_script() -> str:
    helper = _inline_script(_read("brand-charts.js").strip())
    return (
        f'<script src="https://cdn.jsdelivr.net/npm/chart.js@{CHARTJS_VERSION}'
        '/dist/chart.umd.min.js"></script>\n'
        "<script>\n" + helper + "\n</script>"
    )


def _icons_doc() -> dict:
    global _ICONS_CACHE
    if _ICONS_CACHE is None:
        _ICONS_CACHE = json.loads(_read("icons.json"))
    return _ICONS_CACHE


def _icon_name(brand: dict, semantic: str) -> str:
    family = brand["design"]["icons"]["family"]
    entry = _icons_doc()["icons"].get(semantic, {})
    # Never fall back to another family: unresolved is better than the wrong set.
    return entry.get(family) or f"{family}:{semantic}"


def _resolve_icon_family(markup: str, brand: dict) -> str:
    """Rewrite the skeletons' Fluent icon names to the brand's icon family.

    Skeletons use Fluent names as the neutral default. ``assets/icons.json``
    maps each semantic key to every supported family, so the reverse lookup
    translates only names the map knows; unknown names stay unchanged.
    """

    family = brand["design"]["icons"]["family"]
    if family == "fluent":
        return markup

    reverse: dict[str, str] = {}
    for semantic, names in _icons_doc()["icons"].items():
        fluent = names.get("fluent")
        if fluent and fluent not in reverse:
            reverse[fluent] = semantic

    def replace(match: re.Match[str]) -> str:
        value = match.group(2)
        semantic = reverse.get(value)
        if semantic is None:
            return match.group(0)
        target = _icons_doc()["icons"][semantic].get(family)
        if not target:
            return match.group(0)
        return match.group(1) + target + match.group(3)

    return re.sub(r'(icon=")([^"]+)(")', replace, markup)


def _font_families(brand: dict) -> list[str]:
    families: list[str] = []
    type_block = brand["design"]["type"]
    for role in ("display", "body"):
        family = type_block[role]["family"]
        if family not in families:
            families.append(family)
    return families


def _font_links(brand: dict) -> str:
    # No weight axis on purpose: single-weight display families reject
    # ``wght@400;600;700`` and would lose the whole stylesheet. The CSS stack
    # from the brand model remains the safety net when a family is not on Google.
    query = "&".join(
        f"family={quote_plus(family)}" for family in _font_families(brand)
    )
    return (
        '<link href="https://fonts.googleapis.com/css2?'
        + query
        + '&display=swap" rel="stylesheet">'
    )


def _type_scale(theme_css: str) -> list[tuple[str, int, str]]:
    """Read the generated scale back from theme.css (single source of truth)."""

    sizes: list[tuple[str, int]] = []
    for match in re.finditer(r"--b-text-([a-z0-9]+):\s*(\d+)px;", theme_css):
        name = match.group(1)
        if name not in {item[0] for item in sizes}:
            sizes.append((name, int(match.group(2))))
    leadings = dict(re.findall(r"--b-leading-([a-z0-9]+):\s*([0-9.]+);", theme_css))
    return [(name, size, leadings.get(name, "")) for name, size in sizes]


def _root_colors(theme_css: str) -> dict[str, str]:
    """Semantic colour tokens from the ``:root`` block (the light/default set)."""

    match = re.search(r":root\s*\{(.*?)\n\}", theme_css, re.S)
    block = match.group(1) if match else theme_css.split("}", 1)[0]
    colors: dict[str, str] = {}
    for name, value in re.findall(r"--b-([a-z0-9-]+):\s*(#[0-9A-Fa-f]{6});", block):
        colors.setdefault(name, value.upper())
    return colors


def _rgb(value: str) -> str:
    red, green, blue = (int(value[index : index + 2], 16) for index in (1, 3, 5))
    return f"{red} {green} {blue}"


def _slugify(name: str) -> str:
    normalized = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", normalized.lower()).strip("-")
    return slug or "color"


def _initials(name: str) -> str:
    words = [word for word in re.split(r"\s+", name.strip()) if word]
    if not words:
        return "B"
    if len(words) == 1:
        return words[0][:1].upper()
    return (words[0][:1] + words[1][:1]).upper()


def _mark(size_class: str = "") -> str:
    classes = ("be-mark " + size_class).strip()
    return f'<svg class="{classes}" aria-hidden="true"><use href="#be-mark"/></svg>'


def _wordmark(name: str) -> str:
    return f'<span class="be-wordmark">{_esc(name)}</span>'


def _monogram(name: str) -> str:
    return f'<span class="be-monogram" aria-hidden="true">{_esc(_initials(name))}</span>'


def _lockup(variant: str, name: str) -> str:
    if variant == "C":
        inner = _mark() + _wordmark(name)
    elif variant == "B":
        inner = _monogram(name)
    else:
        inner = _wordmark(name)
    return f'<span class="be-brand" role="img" aria-label="{_esc(name)}">{inner}</span>'


def _logo_for_nav(variant: str, name: str) -> str:
    if variant == "C":
        return (
            f'<svg class="be-mark size-3 text-accent" role="img" aria-label="{_esc(name)}">'
            '<use href="#be-mark"/></svg>'
        )
    if variant == "B":
        return (
            f'<span class="be-monogram" role="img" aria-label="{_esc(name)}">'
            f"{_esc(_initials(name))}</span>"
        )
    return (
        f'<span class="be-wordmark text-sm text-accent" role="img" aria-label="{_esc(name)}">'
        f"{_esc(name)}</span>"
    )


def _logo_size_samples(
    variant: str, name: str, logo: str | None = None
) -> str:
    items: list[str] = []
    for pixels in (16, 24, 48):
        if logo:
            body = _logo_with_size(logo, pixels)
        elif variant == "C":
            body = (
                f'<svg class="be-mark" style="width:{pixels}px;height:{pixels}px" '
                'aria-hidden="true"><use href="#be-mark"/></svg>'
            )
        elif variant == "B":
            font = max(10, pixels // 2)
            body = (
                f'<span class="be-monogram" aria-hidden="true" style="width:{pixels}px;'
                f'height:{pixels}px;font-size:{font}px">{_esc(_initials(name))}</span>'
            )
        else:
            body = f'<span class="be-wordmark" style="font-size:{pixels}px">{_esc(name)}</span>'
        items.append(
            f'<div class="border border-dashed border-line-strong p-1">{body}</div>'
        )
    return "\n        ".join(items)


# ---------------------------------------------------------------------------
# Content mode: demo block, visible label and real-mode placeholders
# ---------------------------------------------------------------------------


#: ``## Demo`` field -> token suffix (``DEMO_<SUFFIX>``).
_DEMO_TOKEN_SLUGS: dict[str, str] = {
    "Empresa": "EMPRESA",
    "Oferta": "OFERTA",
    "Pessoa 1": "PESSOA_1",
    "Pessoa 2": "PESSOA_2",
    "Depoimento": "DEPOIMENTO",
    "Autor": "AUTOR",
    "Contato": "CONTATO",
    "Legal": "LEGAL",
    "Imagem 1": "IMAGEM_1",
    "Imagem 2": "IMAGEM_2",
    "Case": "CASE",
}

#: Real-mode counterpart of each demo field: the v0.3 placeholder.
_REAL_DEMO_FIELDS: dict[str, str] = {
    "Empresa": "[placeholder — empresa cliente]",
    "Oferta": "[placeholder — oferta em uma linha]",
    "Pessoa 1": "[placeholder — nome · papel]",
    "Pessoa 2": "[placeholder — nome · papel]",
    "Depoimento": "[placeholder — citação real, com autorização de uso.]",
    "Autor": "[placeholder — nome · papel · empresa]",
    "Contato": "[placeholder — e-mail]",
    "Legal": "[placeholder — dados legais e ano]",
    "Imagem 1": "[placeholder — assunto da imagem]",
    "Imagem 2": "[placeholder — assunto da imagem]",
    "Case": "[placeholder — caso em uma linha]",
}

_METRIC_FIELDS = ("Métrica 1", "Métrica 2", "Métrica 3", "Métrica 4")


def _content_mode(brand: dict) -> str:
    """``demo`` (default) or ``real``; invalid values already fail at parse."""

    return "real" if str(brand.get("content") or "demo").strip().lower() == "real" else "demo"


def _is_demo(brand: dict) -> bool:
    return _content_mode(brand) == "demo"


def _clean_demo_text(brand: dict, value: object, fallback: str) -> str:
    """Demo copy must never surface a ``[placeholder]`` from the brand prose.

    The marker may sit mid-string (``"Marca de bairro. [placeholder …]"``), so
    the whole value is dropped, not just values that start with it.
    """

    text = str(value or "").strip()
    if _is_demo(brand) and "[placeholder" in text.lower():
        return fallback
    return text


def _demo_data(brand: dict) -> dict[str, str]:
    """The complete demo block for ``brand`` (empty in real mode)."""

    if not _is_demo(brand):
        return {}
    rows = brand.get("demo") if isinstance(brand.get("demo"), dict) else {}
    return demo_content.merge_demo(brand, rows)


def _copy(brand: dict, key: str) -> str:
    """Escaped demo/real copy for one :data:`CONTENT_COPY` token."""

    demo_value, real_value = CONTENT_COPY[key]
    return _esc(demo_value if _is_demo(brand) else real_value)


def _metric_parts(value: str) -> tuple[str, str, str]:
    """Split a demo metric on ``·`` only when the cell carries the parts.

    A refined single-cell metric (``"99,9% de disponibilidade no trimestre"``)
    is the whole value; base and period stay empty instead of leaking a
    placeholder in derived copy.
    """

    parts = [part.strip() for part in str(value).split("·") if part.strip()]
    if len(parts) >= 3:
        return parts[0], parts[1], parts[2]
    if len(parts) == 2:
        return parts[0], parts[1], ""
    if parts:
        return parts[0], "", ""
    return "", "", ""


def _handle(company: str) -> str:
    slug = _slugify(company).replace("-", "") or "marca"
    return "@" + slug


def _demo_note(brand: dict) -> str:
    """The visible demo label element, or ``""`` in real mode.

    ``data-demo-label="demo"`` is the stable marker the checker requires;
    ``data-demo-note`` stays for the older hook. The text is the localized
    label for the brand language, not a fixed Portuguese string.
    """

    if not _is_demo(brand):
        return ""
    labels = demo_content.demo_labels(brand)
    return (
        '<p data-demo-label="demo" data-demo-note class="text-xs text-fg-subtle">'
        f"{_esc(labels['note'])}</p>"
    )


def _content_mapping(brand: dict) -> dict[str, str]:
    """Every ``DEMO_*`` token: the demo block and the generic copy slots.

    In demo mode the values are fictional and labeled by the localized demo
    label; in real mode the same slots carry the v0.3 placeholders (or nothing,
    for the label).
    """

    mode = _content_mode(brand)
    labels = demo_content.demo_labels(brand)
    demo = _demo_data(brand)
    mapping: dict[str, str] = {"CONTENT": mode, "DEMO_NOTE": _demo_note(brand)}

    for key, (demo_value, real_value) in CONTENT_COPY.items():
        mapping[key] = _esc(demo_value if mode == "demo" else real_value)

    # Chart tokens sit inside a <script>: they are JavaScript literals, not HTML.
    for key in ("DEMO_CHART_LABELS", "DEMO_CHART_SERIES", "DEMO_CHART_DATA"):
        demo_value, real_value = CONTENT_COPY[key]
        mapping[key] = demo_value if mode == "demo" else real_value

    if mode == "demo":
        mapping["DEMO_SOCIAL_IMAGE_CAPTION"] = _esc(labels["social_image_caption"])

    for field, slug in _DEMO_TOKEN_SLUGS.items():
        value = demo.get(field, "") if mode == "demo" else _REAL_DEMO_FIELDS[field]
        mapping["DEMO_" + slug] = _esc(value)

    for index, field in enumerate(_METRIC_FIELDS, start=1):
        if mode == "demo":
            full = demo.get(field, "")
            value, base, period = _metric_parts(full)
            # A refined single-cell metric has no base/period: use a neutral
            # localized fallback so no KPI renders an empty <dt>, <p> or <td>.
            base = base or labels["metric_base"]
            period = period or labels["metric_period"]
            label = base
        else:
            full = "[placeholder — indicador · valor · base e período]"
            value = "[00%]" if index == 2 else "[00]"
            base = "[placeholder — indicador]"
            period = "[placeholder — base e período]"
            label = "[placeholder — rótulo]"
        prefix = f"DEMO_METRICA_{index}"
        mapping[prefix] = _esc(full)
        mapping[prefix + "_VALOR"] = _esc(value)
        mapping[prefix + "_BASE"] = _esc(base)
        mapping[prefix + "_PERIODO"] = _esc(period)
        mapping[prefix + "_LABEL"] = _esc(label)

    # Derived copy that stitches the demo block into a format.
    territory = _clean_demo_text(
        brand,
        brand.get("territory"),
        "Marca de bairro, com método e sem cerimônia.",
    )
    company = demo.get("Empresa", "")
    contact = demo.get("Contato", "")
    legal = demo.get("Legal", "")
    person1, person2 = (
        demo.get("Pessoa 1", ""),
        demo.get("Pessoa 2", ""),
    )
    name1 = person1.split(" · ")[0] if person1 else ""
    name2 = person2.split(" · ")[0] if person2 else ""
    metric1 = demo.get("Métrica 1", "")
    m1_value, m1_base, m1_period = _metric_parts(metric1)
    offer = demo.get("Oferta", "")
    case = demo.get("Case", "")
    image2 = demo.get("Imagem 2", "")

    derived: dict[str, tuple[str, str]] = {
        "DEMO_BRAND_LINE": (
            territory,
            "[placeholder — uma linha sobre a marca.]",
        ),
        "DEMO_FOOTER_LINE": (
            " · ".join(part for part in (contact, labels["city"], legal) if part),
            "[placeholder — contato · cidade · dados legais]",
        ),
        "DEMO_REPORT_META": (
            f"Últimos 90 dias · {person1} · {company}"
            if person1
            else "Últimos 90 dias",
            "[placeholder — período · responsável · versão]",
        ),
        "DEMO_REPORT_SUMMARY": (
            f"{case} O recorte cobre 90 dias e está no bloco Demo."
            if case
            else "O caso fictício cobre 90 dias e está no bloco Demo.",
            "[placeholder — três frases: o que mudou, por quê e o que fazer "
            "agora.]",
        ),
        "DEMO_REPORT_ACTION_1": (
            f"Repetir o recorte no próximo ciclo · {name1} · 30 dias",
            "[placeholder — ação 01 · dono · prazo]",
        ),
        "DEMO_REPORT_ACTION_2": (
            f"Medir a espera na operação toda semana · {name2} · 60 dias",
            "[placeholder — ação 02 · dono · prazo]",
        ),
        "DEMO_REPORT_ACTION_3": (
            f"Publicar o fechamento do trimestre · {name1} · 90 dias",
            "[placeholder — ação 03 · dono · prazo]",
        ),
        "DEMO_DECK_CONTEXT": (
            f"Caso de demonstração · {company}"
            if company
            else "Caso de demonstração",
            "[placeholder — contexto · área · data]",
        ),
        "DEMO_DECK_PRESENTER": (
            person1 or "Equipe de demonstração",
            "[placeholder — quem apresenta · time]",
        ),
        "DEMO_DECK_NUMBER": (
            m1_value or "00",
            "[+00%]",
        ),
        "DEMO_DECK_NUMBER_MEANING": (
            m1_base or "resultado do período",
            "[placeholder — o que o número significa]",
        ),
        "DEMO_DECK_NUMBER_BASE": (
            f"{m1_period} · {company}".strip(" ·")
            or "período do bloco Demo",
            "[placeholder — base de comparação e período.]",
        ),
        "DEMO_DECK_CLOSING_CONTACT": (
            contact or "contato@example.com",
            "[placeholder — contato · canal]",
        ),
        "DEMO_APP_ROW_1_PERSON": (
            name1 or "Pessoa de demonstração",
            "[placeholder — pessoa]",
        ),
        "DEMO_APP_ROW_2_PERSON": (
            name2 or "Pessoa de demonstração",
            "[placeholder — pessoa]",
        ),
        "DEMO_APP_ROW_3_PERSON": (
            name1 or "Pessoa de demonstração",
            "[placeholder — pessoa]",
        ),
        "DEMO_APP_PRODUCT": (
            f"{company} · registros" if company else "Registros",
            "[placeholder — produto]",
        ),
        "DEMO_SOCIAL_HANDLE": (
            _handle(company) if company else "@marca",
            "@[placeholder]",
        ),
        "DEMO_SOCIAL_PROFILE": (
            _handle(company) if company else "@marca",
            "[placeholder — @perfil]",
        ),
        "DEMO_SOCIAL_PHRASE": (
            offer or "Oferta de demonstração, feita para o dia de hoje.",
            "[placeholder — uma frase que interrompe o feed.]",
        ),
        "DEMO_SOCIAL_IMAGE_OBJECTIVE": (
            f"{labels['social_image']}: {image2}."
            if image2
            else labels["social_image_fallback"],
            "[placeholder — o que a imagem precisa mostrar e onde entra o recorte.]",
        ),
        "DEMO_KIT_PROMISE": (
            "Oferta de demonstração para o dia de hoje",
            "[placeholder — promessa em uma frase]",
        ),
        "DEMO_KIT_AUDIENCE": (
            case or "O que muda para quem vive o dia a dia.",
            "[placeholder — para quem e o que muda.]",
        ),
    }
    if mode == "demo" and offer:
        derived["DEMO_KIT_PROMISE"] = (offer, "[placeholder — promessa em uma frase]")
    for key, (demo_value, real_value) in derived.items():
        mapping[key] = _esc(demo_value if mode == "demo" else real_value)

    return mapping


DEFAULT_NAV: dict[str, str] = {"conteudo": "Conteúdo"}

# App shell navigation: the same destinations the sidebar exposes, so the
# topbar never leaves 768–1023px (or the 375px disclosure) without nav.
APP_NAV: dict[str, str] = {
    "conteudo": "Visão geral",
    "lista": "Registros",
    "tendencia": "Relatórios",
    "conta": "Conta",
}

# Brand radius profile -> toggle shape. Sharp is square, soft keeps the small
# radius, round becomes a pill.
_TOGGLE_SHAPE: dict[str, str] = {
    "sharp": "be-toggle--square",
    "soft": "be-toggle--soft",
    "round": "be-toggle--pill",
}


def _chrome_variant(table: dict[str, str], recipe: str, kind: str) -> str:
    if recipe not in table:
        raise ValueError(
            f"unknown recipe {recipe!r} for {kind} chrome "
            f"(choose from {', '.join(table)})"
        )
    return table[recipe]


def _radius_profile(brand: dict) -> str:
    """Return ``sharp``/``soft``/``round`` from ``design.shape.radius``.

    The parser expands a named profile into per-step pixels before the renderer
    sees it, so the profile is inferred from the radius scale itself.
    """

    radius = ((brand.get("design") or {}).get("shape") or {}).get("radius", "soft")
    if isinstance(radius, str):
        profile = radius.strip().lower()
        return profile if profile in _TOGGLE_SHAPE else "soft"
    if isinstance(radius, dict):
        try:
            medium = float(radius.get("md", 12))
        except (TypeError, ValueError):
            return "soft"
        if medium <= 2:
            return "sharp"
        if medium >= 16:
            return "round"
    return "soft"


def _theme_modes(brand: dict) -> tuple[str, ...]:
    modes = (
        ((brand.get("design") or {}).get("theme") or {}).get("modes")
        or DEFAULT_THEME_MODES
    )
    return tuple(str(mode) for mode in modes)


def _both_modes(brand: dict) -> bool:
    modes = _theme_modes(brand)
    return "light" in modes and "dark" in modes


def _dark_only(brand: dict) -> bool:
    return _theme_modes(brand) == ("dark",)


def _cover_classes(brand: dict) -> tuple[str, str, str, str]:
    """Cover/chrome classes that keep a dark-only brand from opening on a band.

    Light and dual-mode brands keep the brand band. A dark-only brand opens the
    manual and kit on a quiet surface instead, so the cover reads as dark
    editorial material rather than a light band pasted into the theme.
    """

    if _dark_only(brand):
        return (
            "border border-line bg-surface p-4 text-fg md:p-6",
            "text-accent",
            "text-fg-muted",
            "border border-line bg-surface p-6 md:p-10",
        )
    return (
        "bg-band p-4 text-on-band md:p-6",
        "text-band-accent",
        "text-on-band-muted",
        "",
    )


def _toggle_icon(brand: dict, semantic: str, placement: str) -> str:
    """Sun/moon glyph for the toggle.

    ``placement="header"`` uses the brand icon family (the page loads Iconify);
    the floating, deck and social placements stay inline SVG because those
    formats do not load the Iconify CDN.
    """

    if placement == "header":
        name = _icon_name(brand, semantic)
        return (
            f'<iconify-icon icon="{_esc(name)}" aria-hidden="true" '
            f'class="be-icon be-icon-{semantic} be-icon--20"></iconify-icon>'
        )
    return ICON_MOON if semantic == "moon" else ICON_SUN


def render_toggle(recipe: str, brand: dict, placement: str = "header") -> str:
    """Render the theme toggle for ``recipe`` (``""`` for a single-mode brand)."""

    variant = _chrome_variant(TOGGLE, recipe, "toggle")
    if not _both_modes(brand):
        return ""

    shape = _TOGGLE_SHAPE[_radius_profile(brand)]
    sun = _toggle_icon(brand, "sun", placement)
    moon = _toggle_icon(brand, "moon", placement)
    if variant == "label":
        inner = f'<span class="be-toggle__label">Tema</span>{moon}{sun}'
    elif variant == "segmented":
        inner = (
            f'<span class="be-toggle__segment">{sun}</span>'
            f'<span class="be-toggle__segment">{moon}</span>'
        )
    elif variant == "switch":
        inner = (
            '<span class="be-toggle__track" aria-hidden="true">'
            '<span class="be-toggle__knob"></span></span>'
            '<span class="be-toggle__label">Tema</span>'
        )
    else:
        inner = moon + sun
    return (
        '<button type="button" data-theme-toggle '
        'aria-label="Alternar tema claro/escuro" aria-pressed="false" '
        f'class="be-toggle be-toggle--{variant} {shape}">{inner}</button>'
    )


_NAV_KEY_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
NAV_LABEL_MAX = 40


def _nav_entries(sections: dict[str, str] | None) -> dict[str, str] | None:
    """Validate an explicit nav map, or return ``None`` for DESIGN.md prose.

    ``sections`` is either a page map for the chrome (``{"contato": "Contato"}``)
    or the DESIGN.md heading → prose map, where the values are paragraphs and
    the keys are headings. A key that folds into a ``MANUAL_SECTIONS`` heading,
    or any multi-line value, marks the whole dict as prose: the default nav is
    used and no labels are extracted. Otherwise the whole dict is a nav map and
    every entry is validated; a non-slug key or a label that is not 1–40
    characters on a single line (``NAV_LABEL_MAX``, no newline) raises
    ``ValueError`` instead of being silently dropped.
    """

    if not isinstance(sections, dict):
        return sections
    if not sections:
        return None

    prose_keys = {
        _fold_heading(key)
        for keys in MANUAL_SECTIONS.values()
        for key in keys
    }
    if any(_fold_heading(str(key)) in prose_keys for key in sections) or any(
        "\n" in str(value) for value in sections.values()
    ):
        return None

    nav: dict[str, str] = {}
    for key, value in sections.items():
        slug = str(key)
        if not _NAV_KEY_RE.match(slug):
            raise ValueError(
                f"sections: {key!r} is not a nav anchor id "
                "(use lowercase letters, digits and hyphens)"
            )
        if not isinstance(value, str):
            raise ValueError(f"sections[{key!r}]: nav label must be a string")
        if "\n" in value or not 0 < len(value) <= NAV_LABEL_MAX:
            raise ValueError(
                f"sections[{key!r}]: nav label must be 1–{NAV_LABEL_MAX} "
                f"characters on a single line, got {value!r}"
            )
        nav[slug] = value
    return nav


def _nav_item(href: str, label: str, current: bool) -> str:
    """One nav link, shared by the topbar and the app sidebar."""

    classes = "block rounded-md px-2 py-1 no-underline "
    if current:
        classes += "bg-primary-soft text-on-primary-soft"
        current_attr = ' aria-current="page"'
    else:
        classes += "be-nav-link"
        current_attr = ""
    return (
        f'<li><a href="{_esc(href)}" class="{classes}"{current_attr}>'
        f"{_esc(label)}</a></li>"
    )


def _app_nav_links(
    brief: composition.Brief, current_page: str
) -> list[tuple[str, str, bool]]:
    """``(href, label, current)`` for every ``role: app`` page.

    Hrefs are relative to ``current_page`` so the same links work in the
    sidebar and in the topbar, including the mobile disclosure.
    """

    current_dir = os.path.dirname(current_page) or "."
    links: list[tuple[str, str, bool]] = []
    for page in brief.pages:
        if page.role != "app":
            continue
        href = os.path.relpath(page.file, current_dir).replace(os.sep, "/")
        links.append((href, page.nav, page.file == current_page))
    return links


def _nav_and_cta(
    sections: dict[str, str] | None,
    recipe: str | None = None,
    app_nav: list[tuple[str, str, bool]] | None = None,
) -> tuple[str, str]:
    """Nav items and the header CTA; section nav is anchored to real sections.

    Formats without explicit sections keep their default nav. An app page of
    an application brief passes ``app_nav``, so the topbar and mobile
    disclosure list the same relative page links as the sidebar (file links,
    not section anchors).
    """

    if sections is not None and not isinstance(sections, dict):
        raise ValueError("sections must map a section id to a label")
    sections = _nav_entries(sections)
    if app_nav:
        items = [_nav_item(*link) for link in app_nav]
    else:
        if sections:
            entries = dict(sections)
        elif recipe == "app":
            entries = dict(APP_NAV)
        else:
            entries = dict(DEFAULT_NAV)
        items = [
            _nav_item(f"#{slug}", label, recipe == "app" and index == 0)
            for index, (slug, label) in enumerate(entries.items())
        ]
    nav = "\n            ".join(items)
    cta = ""
    if sections and "contato" in sections:
        label = sections.get("contato") or "Contato"
        cta = (
            '<a href="#contato" class="be-btn be-btn--primary be-btn--sm no-underline">'
            f"{_esc(label)}</a>"
        )
    return nav, cta


def _fill_chrome(
    markup: str,
    recipe: str,
    brand: dict,
    sections: dict[str, str] | None,
    logo_svg: str | None = None,
    app_nav: list[tuple[str, str, bool]] | None = None,
) -> str:
    design = brand.get("design") or {}
    name = str(brand.get("name") or "Brand")
    logo_variant = str((design.get("logo") or {}).get("variant") or "C")
    logo = _inline_logo(logo_svg, "be-logo")
    nav, cta = _nav_and_cta(sections, recipe, app_nav)
    mapping = {
        "LOGO_HEADER": (
            _brand_lockup(name, logo) if logo else _lockup(logo_variant, name)
        ),
        "BRAND_NAME": _esc(name),
        "NAV": nav,
        "CTA": cta,
        "THEME_TOGGLE": render_toggle(recipe, brand),
        **_content_mapping(brand),
    }
    for key, value in mapping.items():
        markup = markup.replace("{{" + key + "}}", value)
    leftover = re.findall(r"\{\{[A-Z0-9_]+\}\}", markup)
    if leftover:
        raise RuntimeError(
            f"unreplaced chrome placeholders: {sorted(set(leftover))}"
        )
    return markup.strip()


def _strip_theme_toggle(markup: str) -> str:
    """Drop a rendered toggle when the page theme is explicitly locked."""

    return re.sub(
        r'<button[^>]*\bdata-theme-toggle\b[^>]*>.*?</button>\s*',
        "",
        markup,
        flags=re.S,
    )


def render_header(
    recipe: str,
    brand: dict,
    sections: dict[str, str] | None = None,
    logo_svg: str | None = None,
    app_nav: list[tuple[str, str, bool]] | None = None,
) -> str:
    """Render the header partial the recipe selects (``""`` for ``none``)."""

    variant = _chrome_variant(HEADER, recipe, "header")
    if variant == "none":
        return ""
    return _fill_chrome(
        _read(f"partials/header-{variant}.html"),
        recipe,
        brand,
        sections,
        logo_svg,
        app_nav,
    )


def render_footer(
    recipe: str,
    brand: dict,
    sections: dict[str, str] | None = None,
    logo_svg: str | None = None,
) -> str:
    """Render the footer partial the recipe selects (``""`` for ``none``)."""

    variant = _chrome_variant(FOOTER, recipe, "footer")
    if variant == "none":
        return ""
    return _fill_chrome(
        _read(f"partials/footer-{variant}.html"),
        recipe,
        brand,
        sections,
        logo_svg,
    )


def _color_entries(brand: dict) -> list[tuple[str, dict]]:
    block = brand["design"]["colors"]
    entries: list[tuple[str, dict]] = []
    for role in ("canvas", "surface", "ink", "primary", "accent"):
        color = block.get(role)
        if isinstance(color, dict):
            entries.append((role, color))
    for color in block.get("support") or []:
        if isinstance(color, dict):
            entries.append(("support", color))
    return entries


def _color_cards(brand: dict) -> str:
    cards: list[str] = []
    pantone = "a confirmar na prova" if _is_demo(brand) else "[placeholder — confirmar]"
    for role, color in _color_entries(brand):
        slug = _slugify(color["name"])
        note = _clean_demo_text(brand, color.get("note"), "sem nota") or "sem nota"
        cards.append(
            "\n".join(
                (
                    '<article class="rounded-lg border border-line bg-surface p-3">',
                    f'  <div class="be-swatch h-10" style="background-color: var(--b-color-{slug})" '
                    f'role="img" aria-label="Amostra da cor {_esc(color["name"])}"></div>',
                    f'  <h3 class="mt-2 text-lg font-semibold">{_esc(color["name"])}</h3>',
                    '  <dl class="mt-2 space-y-1 text-xs">',
                    f'    <div class="flex justify-between gap-2"><dt class="text-fg-subtle">HEX</dt>'
                    f'<dd class="font-medium">{_esc(color["hex"].upper())}</dd></div>',
                    f'    <div class="flex justify-between gap-2"><dt class="text-fg-subtle">RGB</dt>'
                    f"<dd>{_rgb(color['hex'].upper())}</dd></div>",
                    '    <div class="flex justify-between gap-2"><dt class="text-fg-subtle">Pantone</dt>'
                    f'<dd class="text-right">{_esc(pantone)}</dd></div>',
                    f'    <div class="flex justify-between gap-2"><dt class="text-fg-subtle">Token</dt>'
                    f"<dd>--b-color-{slug}</dd></div>",
                    "  </dl>",
                    f'  <p class="mt-2 text-xs text-fg-subtle">{_esc(ROLE_LABELS.get(role, role))} · {_esc(note)}</p>',
                    "</article>",
                )
            )
        )
    return "\n        ".join(cards)


PAIR_ROLES = (
    ("canvas", "fg", "texto principal sobre o fundo"),
    ("surface", "fg", "texto principal sobre o cartão"),
    ("surface", "fg-muted", "texto secundário"),
    ("primary", "on-primary", "ação sólida"),
    ("band", "on-band", "faixa de marca"),
    ("accent", "on-accent", "destaque sólido"),
    ("highlight", "on-highlight", "realce"),
)


def _pair_rows(theme_css: str) -> str:
    colors = _root_colors(theme_css)
    rows: list[str] = []
    for background, foreground, use in PAIR_ROLES:
        bg = colors.get(background)
        fg = colors.get(foreground)
        if not bg or not fg:
            continue
        ratio = contrast_ratio(fg, bg)
        verdict = "AA" if ratio >= 4.5 else ("AA (texto grande)" if ratio >= 3.0 else "Falha AA")
        rows.append(
            "<tr>"
            f'<td class="font-medium">--b-{background}</td>'
            f"<td>--b-{foreground}</td>"
            f'<td class="tabular-nums">{ratio:.2f}:1</td>'
            f"<td>{verdict}</td>"
            f"<td>{_esc(use)}</td>"
            "</tr>"
        )
    return "\n            ".join(rows)


def _type_rows(theme_css: str) -> str:
    rows: list[str] = []
    for name, size, leading in _type_scale(theme_css):
        rows.append(
            "<tr>"
            f'<td class="font-medium">text-{name}</td>'
            f'<td class="tabular-nums">{size}px</td>'
            f'<td class="tabular-nums">{leading}</td>'
            f'<td><span class="text-{name}">Aa</span></td>'
            "</tr>"
        )
    return "\n            ".join(rows)


def _spacing_rows(unit: int) -> str:
    """Spacing table rows generated from the same unit as ``theme.css``."""

    rows = (
        (1, "respiro mínimo, ícone e etiqueta"),
        (2, "entre linhas de um bloco"),
        (3, "padding de cartão compacto"),
        (4, "padding de cartão e coluna"),
        (6, "entre grupos"),
        (8, "entre seções no celular"),
        (12, "entre seções no desktop"),
        (16, "abertura de página"),
    )
    return "\n            ".join(
        f'<tr><td>--b-space-{step}</td><td>{step * unit}px</td><td>{_esc(use)}</td></tr>'
        for step, use in rows
    )


def _voice_summary(brand: dict) -> str:
    summary = _clean_demo_text(
        brand,
        brand["voice"]["summary"],
        "Fala curta, concreta e sem superlativo.",
    )
    return _esc(summary)


def _voice_rules(brand: dict) -> str:
    voice = brand["voice"]
    demo = _is_demo(brand)

    def list_items(values: list[str], fallback: str) -> str:
        items = [
            item
            for item in values
            if not (demo and "[placeholder" in str(item).lower())
        ]
        return "\n                ".join(
            f"<li>{_esc(item)}</li>" for item in items
        ) or f"<li>{_esc(fallback)}</li>"

    principles_default = (
        "Falar como quem conhece o ofício e o bairro."
        if demo
        else "[placeholder — princípios de voz]"
    )
    avoid_default = (
        "Evitar superlativo e promessa que o caso não prova."
        if demo
        else "[placeholder — o que evitar]"
    )
    principles = list_items(voice["principles"], principles_default)
    avoid = list_items(voice["avoid"], avoid_default)
    person = _clean_demo_text(brand, voice.get("person"), "você")
    emoji = (
        "Emoji só em social, nunca em interface ou relatório."
        if voice["emoji"] == "social-only"
        else "Sem emoji."
    )
    return "\n        ".join(
        (
            '<div class="rounded-lg border border-line bg-surface p-4">',
            '  <h3 class="text-lg font-semibold">Princípios</h3>',
            '  <ul class="mt-3 list-disc space-y-1 pl-4 text-sm text-fg-muted">',
            f"                {principles}",
            "  </ul>",
            "</div>",
            '<div class="rounded-lg border border-line bg-surface p-4">',
            '  <h3 class="text-lg font-semibold">Evitar</h3>',
            '  <ul class="mt-3 list-disc space-y-1 pl-4 text-sm text-fg-muted">',
            f"                {avoid}",
            "  </ul>",
            "</div>",
            '<div class="rounded-lg border border-line bg-surface p-4">',
            '  <h3 class="text-lg font-semibold">Pessoa e emoji</h3>',
            f'  <p class="mt-3 text-sm text-fg-muted">Trate o leitor por “{_esc(person)}”.</p>',
            f'  <p class="mt-1 text-sm text-fg-muted">{_esc(emoji)}</p>',
            "</div>",
        )
    )


def _logo_name(brand: dict) -> str:
    name = brand["design"]["logo"].get("name")
    if not name or (
        _is_demo(brand) and "[placeholder" in str(name).lower()
    ):
        # Demo mode never leaves a placeholder: the brand name is the safe label.
        name = brand.get("name") if _is_demo(brand) else "[placeholder — nome do logo]"
    return _esc(name)


def _somos_list(attributes: list[str]) -> str:
    return "\n            ".join(f"<li>{_esc(item)}</li>" for item in attributes)

def _nao_somos_list(attributes: list[str], brand: dict) -> str:
    items: list[str] = []
    for attribute in attributes:
        opposite = ANTONYMS.get(attribute.casefold())
        if opposite:
            text = opposite
        elif _is_demo(brand):
            text = f"o oposto de {attribute}"
        else:
            text = f"[placeholder — oposto de {attribute}]"
        items.append(f"<li>{_esc(text)}</li>")
    return "\n            ".join(items)


def _chips(attributes: list[str]) -> str:
    return "\n        ".join(
        f'<li class="rounded-full border border-line bg-surface px-2 py-1 text-xs text-fg-muted">{_esc(item)}</li>'
        for item in attributes
    )


def _icon_size_class(size: object) -> str:
    """Nearest generated icon size class; the checker accepts these four."""

    try:
        pixels = int(size)
    except (TypeError, ValueError):
        pixels = 20
    if pixels <= 16:
        return "be-icon--16"
    if pixels >= 32:
        return "be-icon--32"
    if pixels >= 24:
        return "be-icon--24"
    return "be-icon--20"


def _icon_samples(brand: dict) -> str:
    family = brand["design"]["icons"]["family"]
    size_class = _icon_size_class(brand["design"]["icons"]["size"])
    samples = (
        ("home", "início"),
        ("search", "busca"),
        ("settings", "ajustes"),
        ("users", "pessoas"),
        ("chart-line", "dados"),
        ("calendar", "agenda"),
    )
    cards: list[str] = []
    for semantic, label in samples:
        name = _icon_name(brand, semantic)
        cards.append(
            "\n".join(
                (
                    '<div class="rounded-lg border border-line bg-surface p-4">',
                    f'  <p class="flex items-center gap-2 text-sm font-medium">',
                    f'    <iconify-icon icon="{_esc(name)}"'
                    f' aria-hidden="true" class="{size_class} text-fg-muted"></iconify-icon>',
                    f"    {_esc(label)}",
                    "  </p>",
                    f'  <code class="mt-2 block text-xs text-fg-subtle">{_esc(name)}</code>',
                    "</div>",
                )
            )
        )
    cards.append(
        "\n".join(
            (
                '<div class="rounded-lg border border-line bg-surface p-4">',
                '  <p class="text-xs font-semibold uppercase tracking-widest text-fg-subtle">Família</p>',
                f'  <p class="mt-2 text-lg font-semibold">{_esc(family)}</p>',
                f'  <code class="mt-2 block text-xs text-fg-subtle">design.icons.family</code>',
                "</div>",
            )
        )
    )
    return "\n        ".join(cards)


def _chart_swatches() -> str:
    return "\n        ".join(
        f'<div class="h-10 w-10 rounded-md bg-chart-{index}" role="img" '
        f'aria-label="chart-{index}"></div>'
        for index in range(1, 9)
    )


def _feedback_cards(brand: dict) -> str:
    roles = (
        ("success", "Sucesso", "check-circle", "DEMO_FEEDBACK_SUCCESS"),
        ("warning", "Atenção", "alert-triangle", "DEMO_FEEDBACK_WARNING"),
        ("danger", "Erro", "alert-circle", "DEMO_FEEDBACK_DANGER"),
        ("info", "Informação", "info", "DEMO_FEEDBACK_INFO"),
    )
    cards: list[str] = []
    for role, label, semantic, copy_key in roles:
        icon = _icon_name(brand, semantic)
        body = _copy(brand, copy_key)
        cards.append(
            "\n".join(
                (
                    f'<div class="rounded-lg bg-{role}-soft p-3">',
                    f'  <p class="flex items-center gap-2 text-sm font-semibold text-on-{role}-soft">',
                    f'    <iconify-icon icon="{_esc(icon)}" aria-hidden="true"'
                    f' class="be-icon--16 text-{role}"></iconify-icon>',
                    f"    {label}",
                    "  </p>",
                    f'  <p class="mt-1 text-sm text-fg-muted">{body}</p>',
                    f'  <code class="mt-2 block text-xs text-on-{role}-soft">bg-{role}-soft · text-on-{role}-soft</code>',
                    "</div>",
                )
            )
        )
    return "\n        ".join(cards)


def _component_samples(brand: dict, full: bool = False, scope: str = "manual") -> str:
    """Canonical component specimens built from the ``be-*`` primitives.

    The manual gets the two core patterns; the brand-kit gets the full proof,
    including table and states. Both consume the same markup source, so the
    component sheet, manual and kit cannot drift into raw ``h-*`` markup.
    """

    info_icon = _icon_name(brand, "info")
    field_label = _copy(brand, "DEMO_FIELD_LABEL")
    field_help = _copy(brand, "DEMO_FIELD_HELP")
    callout = _copy(brand, "DEMO_CALLOUT")
    state_note = _copy(brand, "DEMO_STATE_NOTE")
    blocks = [
        "\n".join(
            (
                '<div class="rounded-lg border border-line bg-surface p-4">',
                '  <h3 class="text-lg font-semibold">Ações</h3>',
                '  <div class="mt-3 flex flex-wrap items-center gap-2">',
                '    <button type="button" class="be-btn be-btn--primary">Primária</button>',
                '    <button type="button" class="be-btn be-btn--secondary">Secundária</button>',
                '    <a href="#componentes" class="text-sm text-link">Ação terciária</a>',
                "  </div>",
                "</div>",
            )
        ),
        "\n".join(
            (
                '<div class="rounded-lg border border-line bg-surface p-4">',
                '  <h3 class="text-lg font-semibold">Campos</h3>',
                f'  <label for="{_esc(scope)}-campo" class="mt-3 block text-sm font-medium">{field_label}</label>',
                f'  <input id="{_esc(scope)}-campo" name="campo" type="text" class="be-input mt-1 w-full">',
                f'  <p class="mt-1 text-xs text-fg-subtle">{field_help}</p>',
                "</div>",
            )
        ),
        "\n".join(
            (
                '<div class="rounded-lg bg-info-soft p-3">',
                '  <p class="flex items-center gap-2 text-sm font-semibold text-on-info-soft">',
                f'    <iconify-icon icon="{_esc(info_icon)}" aria-hidden="true" class="be-icon--16 text-info"></iconify-icon>',
                "    Callout",
                "  </p>",
                f'  <p class="mt-1 text-sm text-fg-muted">{callout}</p>',
                "</div>",
            )
        ),
        "\n".join(
            (
                '<div class="rounded-lg border border-line bg-surface p-4">',
                '  <h3 class="text-lg font-semibold">Etiquetas e estados</h3>',
                '  <div class="mt-3 flex flex-wrap items-center gap-2">',
                '    <span class="be-chip">Etiqueta</span>',
                '    <span class="be-badge bg-success-soft text-on-success-soft">Concluído</span>',
                '    <span class="be-chip">Neutra</span>',
                "  </div>",
                f'  <p class="mt-3 text-sm text-fg-muted">{state_note}</p>',
                "</div>",
            )
        ),
    ]
    if full:
        blocks.extend(
            [
                "\n".join(
                    (
                        '<div class="be-scroll-x rounded-lg border border-line bg-surface">',
                        '  <table class="be-table min-w-[480px]">',
                        "    <caption>Amostra de tabela — caption descreve o recorte e th nomeia cada coluna.</caption>",
                        "    <thead><tr><th scope=\"col\">Item</th><th scope=\"col\">Status</th><th scope=\"col\" class=\"text-right\">Valor</th></tr></thead>",
                        "    <tbody>",
                        f'      <tr><td class="font-medium">{_copy(brand, "DEMO_KIT_ITEM_A")}</td><td>{_copy(brand, "DEMO_KIT_STATUS_A")}</td><td class="text-right tabular-nums">{_copy(brand, "DEMO_KIT_VALUE_A")}</td></tr>',
                        f'      <tr><td class="font-medium">{_copy(brand, "DEMO_KIT_ITEM_B")}</td><td>{_copy(brand, "DEMO_KIT_STATUS_B")}</td><td class="text-right tabular-nums">{_copy(brand, "DEMO_KIT_VALUE_B")}</td></tr>',
                        "    </tbody>",
                        "  </table>",
                        "</div>",
                    )
                ),
                "\n".join(
                    (
                        '<div class="rounded-lg border border-dashed border-line-strong bg-surface p-6 text-center">',
                        f'  <iconify-icon icon="{_esc(_icon_name(brand, "file"))}" aria-hidden="true" class="be-icon--32 text-fg-subtle"></iconify-icon>',
                        '  <p class="mt-2 text-sm font-semibold">Nada por aqui ainda</p>',
                        f'  <p class="mt-1 text-sm text-fg-muted">{_copy(brand, "DEMO_EMPTY_BODY")}</p>',
                        "</div>",
                        '<div role="status" aria-live="polite" class="min-w-0 rounded-lg border border-line bg-surface p-4">',
                        '  <span class="sr-only">Carregando…</span>',
                        '  <div class="h-2 w-2/3 animate-pulse rounded-full bg-surface-muted"></div>',
                        '  <div class="mt-2 h-2 w-full animate-pulse rounded-full bg-surface-muted"></div>',
                        '  <div class="mt-2 h-2 w-4/6 animate-pulse rounded-full bg-surface-muted"></div>',
                        "</div>",
                    )
                ),
            ]
        )
    return "\n        ".join(blocks)


def _composition_rules(brand: dict) -> str:
    composition = brand["design"]["composition"]
    direction = composition["direction"]
    cards = (
        (
            "Direção",
            direction,
            DIRECTION_NOTES.get(direction, "derive a composição da rota aprovada"),
        ),
        ("Medida", composition["measure"], "largura máxima de leitura; não estique o texto"),
        ("Grid", composition["grid"], "colunas do desktop; no celular, uma coluna"),
    )
    return "\n        ".join(
        "\n".join(
            (
                '<div class="rounded-lg border border-line bg-surface p-4">',
                f'  <p class="text-xs font-semibold uppercase tracking-widest text-fg-subtle">{_esc(title)}</p>',
                f'  <p class="mt-2 text-lg font-semibold">{_esc(value)}</p>',
                f'  <p class="mt-1 text-sm text-fg-muted">{_esc(note)}.</p>',
                "</div>",
            )
        )
        for title, value, note in cards
    )


def _composition_section(brief: composition.Brief | None = None) -> str:
    """The manual's composition summary: the route rule or the brief's map.

    Without a brief the manual states the rule (route and formats). With a
    brief it lists the experience type, the actual top-level signature, every
    page's role/file/title/nav, its frame (format and optional recipe) and its
    declared interactions. Every brief value is escaped; a page without
    interactions simply omits the list.
    """

    if brief is None:
        return (
            '<p class="mt-2 max-w-3xl text-fg-muted">A composição é definida pela '
            "rota e pelos formatos: o BRIEF.md fixa a experiência, o mapa de "
            "páginas e as interações; este manual confirma a regra e a assinatura "
            "de cada página entregue.</p>"
        )

    count = len(brief.pages)
    plural = "" if count == 1 else "s"
    parts = [
        '<p class="mt-2 max-w-3xl text-fg-muted">Experiência '
        f'<strong class="font-semibold text-fg">{_esc(brief.type)}</strong> '
        f"com {count} página{plural}. Papel, arquivo, título e navegação vêm do "
        "BRIEF.md; formato e receita descrevem o enquadramento, e as interações "
        "listam o que cada página precisa responder.</p>",
    ]
    if brief.signature:
        parts.append(
            '<p class="mt-4 max-w-3xl text-fg"><strong class="font-semibold">'
            f"Assinatura:</strong> {_esc(brief.signature)}</p>"
        )
    parts.append('<dl class="mt-6 grid gap-4 md:grid-cols-2">')
    for page in brief.pages:
        frame = f"formato {page.format}"
        if page.recipe:
            frame += f" · receita {page.recipe}"
        else:
            frame += " · receita padrão do formato"
        rows = (
            ("Papel", page.role),
            ("Formato", page.format),
            ("Título", page.title),
            ("Navegação", page.nav),
        )
        lines = [
            '<div class="rounded-lg border border-line bg-surface p-4">',
            '  <dt class="text-xs font-semibold uppercase tracking-widest text-fg-subtle">'
            f"{_esc(page.file)}</dt>",
            '  <dd class="mt-2">',
            '    <dl class="grid gap-2 text-sm">',
        ]
        for label, value in rows:
            lines.extend(
                (
                    '      <div class="flex justify-between gap-4">',
                    f'        <dt class="text-fg-subtle">{label}</dt>',
                    f'        <dd class="text-right">{_esc(value)}</dd>',
                    "      </div>",
                )
            )
        lines.extend(
            (
                "    </dl>",
                f'    <p class="mt-3 text-sm text-fg-muted">Enquadramento: {_esc(frame)}</p>',
            )
        )
        if page.interactions:
            lines.extend(
                (
                    '    <p class="mt-3 text-xs font-semibold uppercase tracking-widest text-fg-subtle">Interações</p>',
                    '    <ul class="mt-1 list-disc space-y-1 pl-4 text-sm text-fg-muted">',
                )
            )
            lines.extend(f"      <li>{_esc(item)}</li>" for item in page.interactions)
            lines.append("    </ul>")
        lines.extend(("  </dd>", "</div>"))
        parts.append("\n".join(lines))
    parts.append("</dl>")
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# Brandbook prose: grid, iconography, imagery, logo and recipes
# ---------------------------------------------------------------------------

# DESIGN.md extension headings that feed the manual's brandbook placeholders.
# The first heading found wins; a `[placeholder — …]` stub counts as absent so
# the brand-derived default stays in the manual.
MANUAL_SECTIONS: dict[str, tuple[str, ...]] = {
    "GRID_SECTION": ("Layout", "Grid"),
    "ICONOGRAPHY_SECTION": ("Iconography",),
    "IMAGERY_SECTION": ("Imagery",),
    "LOGO_SECTION": ("Logo",),
    "RECIPES_SECTION": ("Recipes",),
}

# Tailwind v4 breakpoints, in px, plus the 375px floor the skill validates at.
BREAKPOINTS = (375, 640, 768, 1024, 1280, 1536)


def _fold_heading(value: str) -> str:
    """Accent/case/punctuation-insensitive heading key."""

    normalized = unicodedata.normalize("NFKD", str(value))
    return re.sub(r"[^a-z0-9]", "", normalized.encode("ascii", "ignore").decode().lower())


def _inline_markdown(text: str) -> str:
    """Escape ``text`` and render the few inline marks the prose uses."""

    escaped = _esc(text)
    escaped = re.sub(r"`([^`]+)`", r'<code class="text-link">\1</code>', escaped)
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<em>\1</em>", escaped)
    return escaped


def _prose_html(prose: str, demo: bool = False) -> str:
    """Render a DESIGN.md prose section as HTML paragraphs and lists.

    Only the marks the template uses are supported (paragraphs, bullet and
    ordered lists, inline code, bold, italic). Headings collapse to a bold
    paragraph so the manual keeps its single ``h1`` and its heading order.
    Blocks that are still a ``[placeholder — …]`` stub are dropped; in demo
    mode any block that still carries a placeholder is dropped too, so a demo
    material never shows one.
    """

    blocks: list[str] = []
    paragraph: list[str] = []
    bullets: list[str] = []
    numbered: list[str] = []

    def flush() -> None:
        nonlocal paragraph, bullets, numbered
        if paragraph:
            text = " ".join(line.strip() for line in paragraph if line.strip())
            if text and not (
                text.startswith("[placeholder")
                or (demo and "[placeholder" in text.lower())
            ):
                blocks.append(
                    f'<p class="text-sm text-fg-muted">{_inline_markdown(text)}</p>'
                )
        if bullets:
            items = "".join(
                f"<li>{_inline_markdown(item)}</li>"
                for item in bullets
                if not (demo and "[placeholder" in item.lower())
            )
            if items:
                blocks.append(
                    '<ul class="list-disc space-y-1 pl-4 text-sm text-fg-muted">'
                    f"{items}</ul>"
                )
        if numbered:
            items = "".join(
                f"<li>{_inline_markdown(item)}</li>"
                for item in numbered
                if not (demo and "[placeholder" in item.lower())
            )
            if items:
                blocks.append(
                    '<ol class="list-decimal space-y-1 pl-4 text-sm text-fg-muted">'
                    f"{items}</ol>"
                )
        paragraph, bullets, numbered = [], [], []

    for line in prose.splitlines():
        stripped = line.strip()
        if not stripped:
            flush()
            continue
        bullet = re.match(r"^[-*]\s+(.*)$", stripped)
        number = re.match(r"^\d+[.)]\s+(.*)$", stripped)
        heading = re.match(r"^#{1,6}\s+(.*)$", stripped)
        if bullet:
            if paragraph or numbered:
                flush()
            bullets.append(bullet.group(1))
        elif number:
            if paragraph or bullets:
                flush()
            numbered.append(number.group(1))
        elif heading:
            flush()
            blocks.append(
                f'<p class="font-semibold text-fg">{_inline_markdown(heading.group(1))}</p>'
            )
        else:
            if bullets or numbered:
                flush()
            paragraph.append(stripped)
    flush()
    if demo:
        blocks = [block for block in blocks if "[placeholder" not in block.lower()]
    return "".join(blocks)


def _design_section(
    sections: dict[str, str] | None, keys: tuple[str, ...], demo: bool = False
) -> str:
    """HTML for the first DESIGN.md prose heading in ``keys`` (or ``""``)."""

    if not isinstance(sections, dict):
        return ""
    wanted = {_fold_heading(key) for key in keys}
    for heading, prose in sections.items():
        if _fold_heading(heading) in wanted:
            rendered = _prose_html(prose, demo)
            if rendered:
                return rendered
    return ""


def _manual_section(
    sections: dict[str, str] | None, name: str, default: str, demo: bool = False
) -> str:
    """DESIGN.md prose for ``name`` when present, otherwise the default."""

    return _design_section(sections, MANUAL_SECTIONS[name], demo) or default


def _grid_columns(brand: dict) -> int:
    match = re.search(r"\d+", str(brand["design"]["composition"].get("grid") or "12"))
    return int(match.group(0)) if match else 12


def _grid_default(brand: dict) -> str:
    unit = brand["design"]["shape"]["unit"]
    columns = _grid_columns(brand)
    mobile = 4
    tablet = 8 if columns <= 12 else 12
    measure = brand["design"]["composition"].get("measure") or "65ch"
    return "\n".join(
        (
            '<p class="text-sm text-fg-muted">Grid primeiro: a malha nasce da '
            "geometria do logo e da medida de leitura, e só então recebe "
            "conteúdo. Layout é consequência do grid, nunca decoração.</p>",
            '<ul class="mt-3 list-disc space-y-1 pl-4 text-sm text-fg-muted">',
            f"  <li><strong>{columns} colunas</strong> no desktop, {tablet} no tablet "
            f"e {mobile} no celular; um bloco ocupa colunas inteiras, nunca frações soltas.</li>",
            "  <li>Gutters fixos em <code class=\"text-link\">--b-gutter</code> (24px): "
            "o respiro entre colunas não muda com a largura.</li>",
            "  <li>Margens laterais iguais ao gutter; o container da receita limita a "
            "medida a <code class=\"text-link\">--b-container</code>.</li>",
            f"  <li>Baseline = a unidade de {unit}px: todo espaçamento vertical é "
            "múltiplo dela, e o ritmo de seção usa "
            "<code class=\"text-link\">--b-section-y</code>.</li>",
            f"  <li>Breakpoints: {' · '.join(str(bp) for bp in BREAKPOINTS)}px; a "
            "versão estreita é a base, não uma redução.</li>",
            "  <li>Bleed é uma decisão por seção: uma faixa pode sangrar enquanto o "
            "corpo mantém a coluna de leitura de "
            f"<code class=\"text-link\">{_esc(measure)}</code>.</li>",
            "</ul>",
        )
    )


def _iconography_default(brand: dict) -> str:
    icons = brand["design"]["icons"]
    family = icons["family"]
    size = icons["size"]
    return "\n".join(
        (
            f'<p class="text-sm text-fg-muted">Família <strong>{_esc(family)}</strong>, '
            f"tamanho base {size}px. Um só conjunto, um só traço: ícone é apoio, "
            "nunca protagonista.</p>",
            '<ul class="mt-3 list-disc space-y-1 pl-4 text-sm text-fg-muted">',
            "  <li>Stroke contínuo e grid modular próprio (24px): o desenho alinha à "
            "malha do componente, não ao olho.</li>",
            "  <li>Tamanhos 16/20/24/32px via <code class=\"text-link\">be-icon--*</code>; "
            "abaixo de 16px o glifo deixa de ser ícone.</li>",
            "  <li>Tiles <code class=\"text-link\">be-tile--32/36/40/48</code> centralizam "
            "o glifo e nunca recebem um segundo ícone.</li>",
            "  <li>Um glifo por ideia; o ícone acompanha um rótulo e não carrega "
            "significado sozinho.</li>",
            "  <li>Exceção de produto/app: um ícone pode ser a ação de um controle "
            "compacto, desde que tenha <code class=\"text-link\">aria-label</code> e "
            "alvo de 44px.</li>",
            "</ul>",
        )
    )


def _imagery_default(brand: dict) -> str:
    imagery = brand["design"]["imagery"]
    mode = imagery["mode"]
    treatment = _clean_demo_text(
        brand, imagery.get("treatment"), "luz natural e recorte limpo"
    )
    texture = "nenhuma imagem de banco" if mode == "none" else f"modo {mode}"
    treatment_text = f" Tratamento: {treatment}." if treatment else ""
    return "\n".join(
        (
            f'<p class="text-sm text-fg-muted">A imagem trabalha para a marca: '
            f"<strong>{_esc(texture)}</strong>.{_esc(treatment_text)}</p>",
            '<ul class="mt-3 list-disc space-y-1 pl-4 text-sm text-fg-muted">',
            "  <li>Assuntos, não adjetivos: pessoa real, produto real, lugar real ou "
            "a textura da marca — nunca uma cena genérica de banco de imagens.</li>",
            "  <li>Tratamento constante em toda a entrega: luz, contraste e recorte "
            "iguais entre páginas.</li>",
            "  <li>Não fazer: filtro que muda a cor da pele, colagem, moldura pesada, "
            "marca d'água, stock óbvio e imagem decorativa sem função.</li>",
            "  <li>Recortes 1:1, 4:5, 16:9 e 3:2; escolha o recorte pela moldura e "
            "mantenha o assunto longe da borda.</li>",
            "  <li>Enquanto o asset real não existe, use "
            "<code class=\"text-link\">placehold.co</code> com as cores da marca e "
            "registre o placeholder na nota de entrega.</li>",
            "  <li><code class=\"text-link\">alt</code> descreve a intenção da imagem, "
            "não o nome do arquivo.</li>",
            "</ul>",
        )
    )


def _recipes_default(brand: dict) -> str:
    design = brand["design"]
    rows: list[str] = []
    for fmt in FORMATS:
        recipe = recipe_for(fmt, design)
        rows.append(
            "<tr>"
            f'<td class="font-medium">{_esc(fmt)}</td>'
            f"<td><code class=\"text-link\">{_esc(recipe)}</code></td>"
            f"<td>{_esc(CONTAINER[recipe])}</td>"
            f"<td>{_esc(HEADER[recipe])} · {_esc(FOOTER[recipe])}</td>"
            f"<td>{_esc(DENSITY[recipe])}</td>"
            "</tr>"
        )
    return "\n".join(
        (
            '<p class="text-sm text-fg-muted">A receita é a gramática da página: '
            "container, chrome, densidade e ritmo. O formato escolhe o conteúdo; a "
            "receita decide a moldura. A rota propõe uma receita por formato e o "
            "usuário reage a ela — não responde a um questionário.</p>",
            '<div class="be-scroll-x mt-4 rounded-lg border border-line bg-surface">',
            '  <table class="be-table min-w-[560px]">',
            "    <caption>Receita efetiva por formato, com o override do DESIGN.md "
            "quando existe.</caption>",
            "    <thead>",
            "      <tr>",
            '        <th scope="col">Formato</th>',
            '        <th scope="col">Receita</th>',
            '        <th scope="col">Container</th>',
            '        <th scope="col">Chrome (header · footer)</th>',
            '        <th scope="col">Densidade</th>',
            "      </tr>",
            "    </thead>",
            "    <tbody>",
            "\n".join(f"      {row}" for row in rows),
            "    </tbody>",
            "  </table>",
            "</div>",
            '<p class="mt-3 text-sm text-fg-muted">Desvios são nomeados: um '
            "<code class=\"text-link\">launch</code> pode usar uma seção "
            "<code class=\"text-link\">document</code>; o manual registra o desvio. "
            "As sete receitas e as alternativas por formato estão em "
            "<code class=\"text-link\">references/recipes.md</code>.</p>",
        )
    )


def _brandbook_sections(
    fmt: str, brand: dict, sections: dict[str, str] | None
) -> dict[str, str]:
    """The manual's brandbook placeholders, filled from prose or defaults."""

    if fmt != "manual":
        return {name: "" for name in MANUAL_SECTIONS}
    defaults = {
        "GRID_SECTION": _grid_default(brand),
        "ICONOGRAPHY_SECTION": _iconography_default(brand),
        "IMAGERY_SECTION": _imagery_default(brand),
        # The manual skeleton already states the approved variant, breathing
        # area and misuses; only DESIGN.md prose adds to it.
        "LOGO_SECTION": "",
        "RECIPES_SECTION": _recipes_default(brand),
    }
    return {
        name: _manual_section(sections, name, defaults[name], _is_demo(brand))
        for name in MANUAL_SECTIONS
    }


def _placehold(width: int, height: int, text: str, bg: str, fg: str) -> str:
    """A placehold.co URL with brand colours (hex without the leading ``#``)."""

    return (
        f"https://placehold.co/{width}x{height}/"
        f"{bg.lstrip('#').upper()}/{fg.lstrip('#').upper()}"
        f"?text={quote_plus(text)}"
    )


def _demo_subject(demo: dict[str, str], index: int) -> str:
    return str(demo.get(f"Imagem {index}") or "Objetos da marca sobre superfície clara")


def demo_image(
    kind: str,
    brand: dict,
    demo: dict[str, str] | None = None,
    width: int = 1200,
    height: int = 800,
    subject_index: int = 1,
) -> str:
    """Demo image for ``kind`` (the brand's ``design.imagery.mode``).

    ``photo`` renders a themed ``placehold.co`` with the demo image subject;
    ``abstract``/``illustration`` render a small inline SVG in the brand colours
    (no base64, no photo). The caption always says it is a demo asset. Real mode
    never calls this: :func:`_image_sample` keeps the v0.3 placeholder/asset.
    """

    mode = str(kind or "").strip().lower()
    demo = demo if isinstance(demo, dict) else {}
    if not demo:
        demo = _demo_data(brand)
    labels = demo_content.demo_labels(brand)
    subject = _demo_subject(demo, subject_index)

    if mode == "none":
        return ""

    design = brand["design"]
    colors = design["colors"]
    canvas = colors["canvas"]["hex"]
    ink = colors["ink"]["hex"]
    primary = colors["primary"]["hex"]

    if mode == "photo":
        theme = design["theme"]
        modes = tuple(theme.get("modes") or DEFAULT_THEME_MODES)
        both = "light" in modes and "dark" in modes
        light_url = _placehold(width, height, subject, canvas, primary)
        if both:
            dark_url = _placehold(width, height, subject, ink, canvas)
            initial_dark = (theme.get("default") or "light") == "dark"
            src = dark_url if initial_dark else light_url
            attrs = (
                f' data-placehold-light="{_esc(light_url)}"'
                f' data-placehold-dark="{_esc(dark_url)}"'
            )
        else:
            src = light_url
            attrs = ""
        return "\n".join(
            (
                '<figure class="rounded-lg border border-line bg-surface p-3">',
                f'  <img src="{_esc(src)}"{attrs} '
                f'alt="{_esc(subject)} — {_esc(labels["photo_alt_suffix"])}" '
                f'class="block h-auto w-full rounded-md" width="{width}" height="{height}" loading="lazy">',
                '  <figcaption class="mt-2 text-xs text-fg-subtle">'
                f"{_esc(labels['photo_caption'])}</figcaption>",
                "</figure>",
            )
        )

    # abstract / illustration: small inline SVG, brand colours only.
    w, h = float(width), float(height)
    label = f"{subject} — {labels['illustration_alt_suffix']}"
    svg = "\n".join(
        (
            f'<svg role="img" aria-label="{_esc(label)}" viewBox="0 0 {width} {height}" '
            'class="block h-auto w-full rounded-md" preserveAspectRatio="xMidYMid slice">',
            f"  <title>{_esc(label)}</title>",
            f'  <rect width="{width}" height="{height}" fill="var(--b-canvas)"/>',
            f'  <circle cx="{w * 0.72:.0f}" cy="{h * 0.30:.0f}" r="{w * 0.17:.0f}" fill="var(--b-primary)"/>',
            f'  <rect x="{w * 0.10:.0f}" y="{h * 0.60:.0f}" width="{w * 0.36:.0f}" '
            f'height="{h * 0.16:.0f}" fill="var(--b-accent)"/>',
            f'  <path d="M {w * 0.08:.0f} {h * 0.38:.0f} Q {w * 0.26:.0f} {h * 0.10:.0f} '
            f'{w * 0.46:.0f} {h * 0.34:.0f} T {w * 0.88:.0f} {h * 0.30:.0f}" '
            'fill="none" stroke="var(--b-ink)" stroke-width="8" stroke-linecap="round"/>',
            f'  <circle cx="{w * 0.84:.0f}" cy="{h * 0.76:.0f}" r="{w * 0.04:.0f}" '
            'fill="var(--b-primary)" opacity="0.55"/>',
            "</svg>",
        )
    )
    return "\n".join(
        (
            '<figure class="rounded-lg border border-line bg-surface p-3">',
            svg,
            '  <figcaption class="mt-2 text-xs text-fg-subtle">'
            f"{_esc(labels['illustration_caption'])}</figcaption>",
            "</figure>",
        )
    )


def _asset_figure(
    brand: dict,
    asset: dict[str, str],
    subject_index: int,
) -> str:
    """A supplied remote image for the manual/kit imagery specimen."""

    demo = _demo_data(brand)
    subject = _demo_subject(demo, subject_index)
    alt = asset.get("alt") or subject
    labels = demo_content.demo_labels(brand)
    caption = asset.get("caption") or labels["photo_caption"]
    credit = asset.get("credit")
    caption_text = f"{caption} · {credit}" if credit else caption
    width_attr = asset.get("width") or ""
    height_attr = asset.get("height") or ""
    dims = (
        f' width="{_esc(width_attr)}" height="{_esc(height_attr)}"'
        if width_attr.isdigit() and height_attr.isdigit()
        else ""
    )
    return "\n".join(
        (
            '<figure class="rounded-lg border border-line bg-surface p-3">',
            f'  <img src="{_esc(asset["src"])}" alt="{_esc(alt)}"{dims} '
            'loading="lazy" decoding="async" '
            'class="block h-auto w-full rounded-md">',
            '  <figcaption class="mt-2 text-xs text-fg-subtle">'
            f"{_esc(caption_text)}</figcaption>",
            "</figure>",
        )
    )


def _image_sample(
    brand: dict,
    width: int = 1200,
    height: int = 800,
    label: str = "imagem da marca",
    subject_index: int = 1,
    images: dict[str, dict[str, str]] | None = None,
) -> str:
    design = brand["design"]
    colors = design["colors"]
    canvas = colors["canvas"]["hex"]
    ink = colors["ink"]["hex"]
    primary = colors["primary"]["hex"]
    imagery = design["imagery"]
    theme = design["theme"]
    modes = tuple(theme.get("modes") or DEFAULT_THEME_MODES)
    both = "light" in modes and "dark" in modes

    if imagery["mode"] == "none":
        treatment = _clean_demo_text(
            brand, imagery.get("treatment"), ""
        )
        treatment = f" {_esc(treatment)}." if treatment else ""
        return "\n".join(
            (
                '<div class="rounded-lg border border-dashed border-line-strong bg-surface p-6">',
                '  <p class="text-sm font-semibold">Sem imagem de banco</p>',
                '  <p class="mt-1 text-sm text-fg-muted">'
                "Esta marca não usa fotografia nem ilustração: a textura vem do CSS "
                f"e dos próprios componentes.{treatment}</p>",
                '  <code class="mt-2 block text-xs text-fg-subtle">design.imagery.mode · none</code>',
                "</div>",
            )
        )

    asset = (images or {}).get(f"image-{subject_index}")
    if asset:
        return _asset_figure(brand, asset, subject_index)

    if _is_demo(brand):
        demo = _demo_data(brand)
        return demo_image(
            imagery["mode"],
            brand,
            demo,
            width=width,
            height=height,
            subject_index=subject_index,
        )

    alt = f"Imagem de exemplo — {imagery.get('treatment') or imagery['mode']}"
    light_url = _placehold(width, height, label, canvas, primary)

    if both:
        dark_url = _placehold(width, height, label, ink, canvas)
        initial_dark = (theme.get("default") or "light") == "dark"
        src = dark_url if initial_dark else light_url
        attrs = (
            f' data-placehold-light="{_esc(light_url)}"'
            f' data-placehold-dark="{_esc(dark_url)}"'
        )
    else:
        src = light_url
        attrs = ""

    return "\n".join(
        (
            '<figure class="rounded-lg border border-line bg-surface p-3">',
            f'  <img src="{_esc(src)}"{attrs} alt="{_esc(alt)}" '
            f'class="block h-auto w-full rounded-md" width="{width}" height="{height}" loading="lazy">',
            '  <figcaption class="mt-2 text-xs text-fg-subtle">'
            "[placeholder — troque pelo asset real; a nota de entrega lista os placeholders.]"
            "</figcaption>",
            "</figure>",
        )
    )


def _gradient_section(brand: dict) -> str:
    gradient = brand["design"]["theme"].get("gradient")
    if not gradient:
        return ""
    angle = gradient.get("angle", 45)
    stops = "três stops" if gradient.get("via") else "dois stops"
    return "\n".join(
        (
            '<div class="mt-8">',
            '  <h3 class="text-xl font-semibold">Gradiente</h3>',
            '  <p class="mt-2 max-w-3xl text-sm text-fg-muted">'
            f"Único gradiente aprovado: {stops} em {float(angle):g}°. Use "
            '<code class="text-link">bg-grad-brand</code>; qualquer outro gradiente é um desvio.</p>',
            '  <div class="mt-3 h-20 rounded-lg bg-grad-brand" role="img" '
            'aria-label="Amostra do gradiente da marca"></div>',
            '  <p class="mt-2 text-xs text-fg-subtle"><code class="text-link">bg-grad-brand</code> · '
            '<code class="text-link">--b-gradient</code></p>',
            "</div>",
        )
    )


def _theme_parts(theme: str | None, brand: dict) -> tuple[str, str, bool, str | None]:
    """Resolve ``(default, lock_attr, wants_toggle, initial_mode)`` for the page."""

    block = brand["design"]["theme"]
    modes = tuple(block.get("modes") or DEFAULT_THEME_MODES)
    default = block.get("default") or ("light" if "light" in modes else modes[0])
    if theme is None:
        theme = default

    if not isinstance(theme, str) or theme not in THEMES:
        raise ValueError(f"unknown theme {theme!r} (choose from {', '.join(THEMES)})")

    both = "light" in modes and "dark" in modes

    if theme == "system":
        if not both:
            raise ValueError(
                "theme 'system' needs a brand with both light and dark modes "
                f"(this brand has: {', '.join(modes)})"
            )
        return "system", "", True, None

    if theme.endswith("-only"):
        mode = theme[: -len("-only")]
        if mode not in modes:
            raise ValueError(
                f"theme {theme!r} is not available: brand modes are {', '.join(modes)}"
            )
        return mode, f' data-theme-lock="{mode}"', False, mode

    if theme not in modes:
        raise ValueError(
            f"theme {theme!r} is not available: brand modes are {', '.join(modes)}"
        )

    if not both:
        # A single-mode brand is always locked and renders no toggle.
        return theme, f' data-theme-lock="{theme}"', False, theme

    return theme, "", True, theme


def _set_initial_theme(page: str, mode: str | None) -> str:
    if mode not in ("light", "dark"):
        return page

    def replace(match: re.Match[str]) -> str:
        attrs = match.group(1)
        if re.search(r"\bdata-theme=", attrs):
            return match.group(0)
        return f'<html{attrs} data-theme="{mode}">'

    return re.sub(r"<html\b([^>]*)>", replace, page, count=1)


def _mark_recipe(body: str, recipe: str, fmt: str) -> str:
    """Tag ``<body>`` with the recipe and give ``<main>`` its container class."""

    container = container_class(recipe, fmt)

    def add_recipe(match: re.Match[str]) -> str:
        tag, attrs = match.group(1), match.group(2)
        if "data-recipe=" in attrs:
            return match.group(0)
        return f'<{tag}{attrs} data-recipe="{_esc(recipe)}">'

    body = re.sub(r"<(body)\b([^>]*)>", add_recipe, body, count=1)

    def add_container(match: re.Match[str]) -> str:
        tag, attrs = match.group(1), match.group(2)
        classes = re.search(r'\bclass="([^"]*)"', attrs)
        if classes is None:
            return f'<{tag}{attrs} class="{container}">'
        current = classes.group(1).split()
        if container in current:
            return match.group(0)
        updated = (
            attrs[: classes.start(1)]
            + " ".join([container, *current])
            + attrs[classes.end(1) :]
        )
        return f"<{tag}{updated}>"

    return re.sub(r"<(main)\b([^>]*)>", add_container, body, count=1)


def _default_app_nav() -> str:
    """One link to ``#conteudo`` so an app shell renders before Task 7."""

    return (
        '<ul class="mt-2 space-y-1 text-sm">'
        '<li><a href="#conteudo" aria-current="page" '
        'class="block rounded-md px-2 py-1 no-underline '
        'bg-primary-soft text-on-primary-soft">Conteúdo</a></li></ul>'
    )


def render_app_nav(brief: composition.Brief, current_page: str) -> str:
    """Sidebar links to the sibling app pages of an application.

    Only pages with ``role == "app"`` are listed, using the page ``nav`` label.
    Every href is relative to ``current_page`` (``os.path.relpath``), so an
    ``app/index.html`` page links to ``ordem.html`` while ``app/ordem.html``
    links back to ``index.html``. Only the page being rendered carries
    ``aria-current="page"``. A brief without app pages keeps the shell's
    default one-link navigation.
    """

    items = [_nav_item(*link) for link in _app_nav_links(brief, current_page)]
    if not items:
        return _default_app_nav()
    return (
        '<ul class="mt-2 space-y-1 text-sm">'
        + "\n            ".join(items)
        + "</ul>"
    )


def _mark_starter(body: str, fmt: str) -> str:
    """Add ``data-composition="starter"`` for delivery starters only."""

    if fmt in {"manual", "brand-kit"}:
        return body

    def add_starter(match: re.Match[str]) -> str:
        tag, attrs = match.group(1), match.group(2)
        if "data-composition=" in attrs:
            return match.group(0)
        return f'<{tag}{attrs} data-composition="starter">'

    return re.sub(r"<(body)\b([^>]*)>", add_starter, body, count=1)


def _mark_shell(body: str, experience: str, composition_state: str) -> str:
    """Set ``data-experience`` and ``data-composition`` on ``<body>``."""

    def add_shell(match: re.Match[str]) -> str:
        tag, attrs = match.group(1), match.group(2)
        attrs = re.sub(r'\sdata-experience="[^"]*"', "", attrs)
        attrs = re.sub(r'\sdata-composition="[^"]*"', "", attrs)
        return (
            f'<{tag}{attrs} data-experience="{_esc(experience)}" '
            f'data-composition="{_esc(composition_state)}">'
        )

    return re.sub(r"<(body)\b([^>]*)>", add_shell, body, count=1)


def _page_mapping(
    fmt: str,
    brand: dict,
    title: str,
    theme: str | None = None,
    sections: dict[str, str] | None = None,
    logo_svg: str | None = None,
    logo_mark_svg: str | None = None,
    images: dict[str, dict[str, str]] | None = None,
    brief: composition.Brief | None = None,
    current_page: str | None = None,
    recipe: str | None = None,
) -> tuple[dict[str, str], str, dict, str | None, str]:
    """Build the shared page mapping without changing starter values.

    ``recipe`` is the optional per-page override (the BRIEF page ``recipe``):
    when given it must name one of ``recipes.RECIPES`` and wins over
    ``recipe_for(fmt, design)``; unknown names raise ``ValueError`` instead of
    falling back silently.
    """

    brand = normalize_brand(brand)
    design = brand["design"]
    if recipe is None:
        recipe = recipe_for(fmt, design)
    elif recipe not in RECIPES:
        raise ValueError(
            f"unknown recipe {recipe!r} in page recipe "
            f"(choose from {', '.join(RECIPES)})"
        )
    built = render_theme(brand, recipe)
    theme_css = built.theme_css
    tailwind_css = built.tailwind_theme_css

    name = brand.get("name") or "Brand"
    attributes = [
        str(item)
        for item in brand["attributes"]
        if not (
            _is_demo(brand)
            and "[placeholder" in str(item).lower()
        )
    ]
    if _is_demo(brand) and not attributes:
        attributes = ["conteúdo fictício", "demonstração"]
    display = design["type"]["display"]
    body_type = design["type"]["body"]
    scale = design["type"].get("scale", {})
    variant = design["logo"]["variant"]
    logo_notes = _clean_demo_text(
        brand,
        design["logo"].get("notes"),
        "Geometria e proporção definidas na fase de logo.",
    )
    unit = design["shape"]["unit"]

    logo_approved = _inline_logo(logo_svg, "be-logo")
    logo_mark = _inline_logo(logo_mark_svg or logo_svg, "be-logo be-logo--mark")
    sprite_parts = _svg_parts(logo_mark_svg or logo_svg)
    sprite_mark = sprite_parts[1] if sprite_parts and sprite_parts[1].strip() else PLACEHOLDER_MARK

    theme_default, theme_lock, wants_toggle, initial = _theme_parts(theme, brand)
    cover_section, cover_kicker, cover_muted, kit_cover = _cover_classes(brand)
    safe_title = _esc(title)
    placement = "floating" if fmt in ("blank", "deck", "social") else "header"
    toggle = render_toggle(recipe, brand, placement) if wants_toggle else ""
    app_nav = None
    if (
        fmt == "app"
        and brief is not None
        and brief.type == "application"
        and current_page
    ):
        app_nav = _app_nav_links(brief, current_page)
    header = render_header(recipe, brand, sections, logo_svg, app_nav)
    if not wants_toggle:
        header = _strip_theme_toggle(header)
    footer = render_footer(recipe, brand, sections, logo_svg)

    mapping = {
        "TITLE": safe_title,
        "BRAND_NAME": _esc(name),
        "LANGUAGE": _esc(brand["language"]),
        "PURPOSE": _esc(
            _clean_demo_text(
                brand,
                brand["purpose"],
                "Uma marca em demonstração, com oferta fictícia e prova declarada.",
            )
        ),
        "PERSONA": _esc(
            _clean_demo_text(
                brand,
                brand["persona"],
                "Pessoas que chegam pelo bairro e decidem no atendimento.",
            )
        ),
        "TERRITORY": _esc(
            _clean_demo_text(
                brand,
                brand["territory"],
                "Um território de demonstração, com textura e luz próprias.",
            )
        ),
        "ARCHETYPE": _esc(
            _clean_demo_text(brand, brand["archetype"], "O Criador")
        ),
        "ATTRIBUTE_LEAD": _esc(" · ".join(attributes[:2])),
        "ATTRIBUTE_CHIPS": _chips(attributes),
        "HEADLINE": safe_title,
        "SOMOS_LIST": _somos_list(attributes),
        "NAO_SOMOS_LIST": _nao_somos_list(attributes, brand),
        "VOICE_SUMMARY": _voice_summary(brand),
        "VOICE_RULES": _voice_rules(brand),
        "COLOR_CARDS": _color_cards(brand),
        "PAIR_ROWS": _pair_rows(theme_css),
        "TYPE_ROWS": _type_rows(theme_css),
        "SPACING_UNIT": f"{unit}px",
        "SPACING_ROWS": _spacing_rows(unit),
        "FEEDBACK_CARDS": _feedback_cards(brand),
        "CHART_SWATCHES": _chart_swatches(),
        "ICON_SAMPLES": _icon_samples(brand),
        "IMAGE_SAMPLE": _image_sample(brand, images=images),
        "SOCIAL_IMAGE": _image_sample(
            brand, 1080, 1350, "imagem do post", 2, images=images
        ),
        "KIT_COMPONENT_SAMPLES": _component_samples(brand, full=True, scope="kit"),
        "COMPOSITION_RULES": _composition_rules(brand),
        "COMPOSITION_SECTION": _composition_section(brief),
        "GRADIENT_SECTION": _gradient_section(brand),
        **_brandbook_sections(fmt, brand, sections),
        "ICONIFY_SCRIPT": _iconify_script() if fmt in FORMAT_ICONS else "",
        "CHART_SCRIPT": _chart_script() if fmt in FORMAT_CHARTS else "",
        "FONT_DISPLAY": _esc(display["family"]),
        "FONT_BODY": _esc(body_type["family"]),
        "SCALE_BASE": _esc(scale.get("base", 16)),
        "SCALE_RATIO": _esc(scale.get("ratio", 1.25)),
        "LOGO_VARIANT": _esc(variant),
        "LOGO_NAME": _logo_name(brand),
        "LOGO_NOTES": _esc(logo_notes),
        "LOGO_APPROVED": logo_approved or _lockup(variant, name),
        "LOGO_HEADER": (
            _brand_lockup(name, logo_approved)
            if logo_approved
            else _lockup(variant, name)
        ),
        "LOGO_MARK_ONLY": logo_mark or _logo_for_nav(variant, name),
        "LOGO_SIZE_SAMPLES": _logo_size_samples(variant, name, logo_approved),
        "LOGO_BREATHING": f"{unit}px",
        "THEME_TOGGLE": toggle,
        "HEADER": header,
        "FOOTER": footer,
        "APP_NAV": _default_app_nav(),
        "COVER_SECTION_CLASS": cover_section,
        "COVER_KICKER_CLASS": cover_kicker,
        "COVER_MUTED_CLASS": cover_muted,
        "KIT_COVER_CLASS": kit_cover,
        "THEME_DEFAULT": theme_default,
        "THEME_LOCK": theme_lock,
        "THEME_JS": _inline_script(THEME_JS),
        "THEME_CSS": _strip_css_comments(theme_css).strip(),
        "TAILWIND_THEME": _strip_css_comments(tailwind_css).strip(),
        "TAILWIND_VERSION": TAILWIND_VERSION,
        "FONT_LINKS": _font_links(brand),
        **_content_mapping(brand),
    }

    return mapping, recipe, brand, initial, sprite_mark


def _finish_page(
    body: str,
    fmt: str,
    mapping: dict[str, str],
    initial: str | None,
    brand: dict | None = None,
    sprite_mark: str | None = None,
) -> str:
    """Finish the body: sprite, demo note, base wrapper, deck JS and checks."""

    if brand is None:
        raise ValueError("_finish_page needs the normalized brand")
    if sprite_mark is None:
        sprite_mark = PLACEHOLDER_MARK

    # Every demo material carries the visible label. Footers render it for the
    # formats that have one; a recipe without a footer still gets the line.
    if _is_demo(brand) and "data-demo-note" not in body and "</main>" in body:
        labels = demo_content.demo_labels(brand)
        body = body.replace(
            "</main>",
            '  <p data-demo-label="demo" data-demo-note '
            'class="be-container py-4 text-xs text-fg-subtle">'
            f"{_esc(labels['note'])}</p>\n  </main>",
            1,
        )

    if "<body" not in body:
        raise RuntimeError(f"skeleton {fmt}.html has no <body>")
    body = re.sub(
        r"(<body[^>]*>)",
        lambda match: match.group(1) + "\n  " + _sprite(sprite_mark),
        body,
        count=1,
    )

    page = _read("base.html")
    known_tokens = {"{{BODY}}", *("{{" + key + "}}" for key in mapping)}
    leftover = sorted(set(re.findall(r"\{\{[A-Z0-9_]+\}\}", page)) - known_tokens)
    if leftover:
        raise RuntimeError(f"unreplaced placeholders in {fmt}: {leftover}")
    for key, value in mapping.items():
        page = page.replace("{{" + key + "}}", value)
    # Check the trusted base template above, before inserting authored copy:
    # literal {{...}} text in a BRIEF slot is content, not a second template.
    page = page.replace("{{BODY}}", body.strip())
    if fmt == "deck":
        page = page.replace("</body>", "<script>\n" + _inline_script(DECK_JS) + "\n</script>\n</body>")
    page = _set_initial_theme(page, initial)

    # Belt and braces: the demo label promises fictional copy, so a leaked
    # placeholder must fail the render instead of reaching the checker.
    if _is_demo(brand) and "[placeholder" in page.lower():
        raise RuntimeError(
            f"demo render for {fmt} still contains a [placeholder]; "
            "demo copy must be fictional (use Conteúdo | real for gaps)"
        )
    return page


def render_page(
    fmt: str,
    brand: dict,
    title: str,
    theme: str | None = None,
    sections: dict[str, str] | None = None,
    logo_svg: str | None = None,
    logo_mark_svg: str | None = None,
    images: dict[str, dict[str, str]] | None = None,
    brief: composition.Brief | None = None,
) -> str:
    """Render one format from a v2 brand object (raw or normalized).

    ``sections`` carries two shapes. Anchor-id → label entries feed the chrome
    nav (``{"contato": "Contato"}``); DESIGN.md heading → prose entries feed the
    manual's brandbook placeholders (``{{GRID_SECTION}}``, ``{{LOGO_SECTION}}``,
    ``{{ICONOGRAPHY_SECTION}}``, ``{{IMAGERY_SECTION}}``, ``{{RECIPES_SECTION}}``),
    falling back to brand-derived defaults when a section is absent or still a
    ``[placeholder — …]`` stub. The default nav links to ``#conteudo``.

    ``brief`` is the optional composition plan. The manual renders its
    experience type, page map, signatures and interactions; other formats
    ignore it, so older calls keep their output.
    """

    if fmt not in FORMATS:
        raise ValueError(f"unknown format {fmt!r} (choose from {', '.join(FORMATS)})")

    mapping, recipe, brand, initial, sprite_mark = _page_mapping(
        fmt, brand, title, theme, sections, logo_svg, logo_mark_svg, images,
        brief=brief,
    )

    body = _read(f"skeletons/{fmt}.html")
    body = _mark_recipe(body, recipe, fmt)
    body = _mark_starter(body, fmt)
    for key, value in mapping.items():
        body = body.replace("{{" + key + "}}", value)
    body = _resolve_icon_family(body, brand)

    return _finish_page(body, fmt, mapping, initial, brand, sprite_mark)


def render_shell(
    fmt: str,
    brand: dict,
    title: str,
    theme: str | None = None,
    experience: str = "formats",
    composition_state: str = "composed",
    brief=None,
    current_page: str | None = None,
    logo_svg: str | None = None,
    logo_mark_svg: str | None = None,
    images=None,
    main: str = "",
    sections: dict[str, str] | None = None,
    recipe: str | None = None,
) -> str:
    """Render an empty delivery shell that later tasks fill with blocks.

    ``recipe`` is the optional per-page override (the BRIEF page ``recipe``);
    when given it must name one of ``recipes.RECIPES`` and wins over
    ``recipe_for(fmt, design)``. ``None`` keeps the format default, so older
    calls render exactly as before.
    """

    if fmt not in FORMATS:
        raise ValueError(f"unknown format {fmt!r} (choose from {', '.join(FORMATS)})")

    # A no-BRIEF app is a single operational surface, not an application and
    # not a generic formats delivery. Explicit non-default markers stay intact.
    if fmt == "app" and brief is None and experience == "formats":
        experience = "surface"

    mapping, recipe, brand, initial, sprite_mark = _page_mapping(
        fmt,
        brand,
        title,
        theme,
        sections,
        logo_svg,
        logo_mark_svg,
        images,
        brief=brief,
        current_page=current_page,
        recipe=recipe,
    )

    # Applications get the sidebar and topbar built from the brief's app pages.
    # Surface, formats and the no-brief path keep the shell's default nav.
    if brief is not None and brief.type == "application" and current_page:
        mapping["APP_NAV"] = render_app_nav(brief, current_page)

    shell_path = SHELLS / f"{fmt}.html"
    if not shell_path.exists():
        raise ValueError(f"no shell for format {fmt!r} (expected {shell_path})")
    body = shell_path.read_text(encoding="utf-8")
    body = _mark_recipe(body, recipe, fmt)
    body = _mark_shell(body, experience, composition_state)
    for key, value in mapping.items():
        body = body.replace("{{" + key + "}}", value)
    body = body.replace("{{MAIN}}", main or "")
    body = _resolve_icon_family(body, brand)

    return _finish_page(body, fmt, mapping, initial, brand, sprite_mark)


def render_blueprint(
    page: composition.PagePlan,
    brief: composition.Brief,
    brand: dict,
    theme: str | None = None,
    sections: dict[str, str] | None = None,
    logo_svg: str | None = None,
    logo_mark_svg: str | None = None,
    images: dict[str, dict[str, str]] | None = None,
) -> str:
    """Assemble one brief page from its block list (structure, not copy).

    ``mapping`` carries the page title, purpose and fixed ``DEMO_*`` tokens;
    per-block slots come only from ``page.content.get(block, {})`` and are
    never invented. Unknown block names raise :class:`blocks.BlockError`.
    An empty ``page.blocks`` leaves ``<!-- compose: ... -->`` inside
    ``<main>`` and adds ``<div data-scaffold="blocks"></div>`` so the
    checker fails even when the app/social shell already supplies an ``h1``.

    The page ``recipe`` (``PagePlan.recipe``) overrides the format default for
    this page: it controls ``data-recipe``, the container class, the
    header/footer/toggle chrome and the density. An unknown page recipe raises
    ``ValueError``; ``None`` keeps the format default.
    """

    seen_blocks: set[str] = set()
    duplicates: list[str] = []
    for name in page.blocks:
        if name in seen_blocks and name not in duplicates:
            duplicates.append(name)
        seen_blocks.add(name)
    if duplicates:
        names = ", ".join(duplicates)
        raise blocks.BlockError(
            f"page {page.file!r} has duplicate block name(s): {names}; "
            "use each catalog block once and use 'custom' for a handwritten "
            "variant (the custom wrapper remains a scaffold until replaced)"
        )

    mapping, _, _, _, _ = _page_mapping(
        page.format, brand, page.title, theme, sections,
        logo_svg, logo_mark_svg, images,
        brief=brief, current_page=page.file, recipe=page.recipe,
    )

    if not page.blocks:
        main = '<!-- compose: ... -->\n<div data-scaffold="blocks"></div>'
    else:
        parts: list[str] = []
        for name in page.blocks:
            parts.append(
                blocks.render_block(name, mapping, page.content.get(name, {}))
            )
        main = "\n".join(parts)

    experience = composition.expected_experience(brief.type, page.role)

    return render_shell(
        page.format,
        brand,
        page.title,
        theme=theme,
        experience=experience,
        composition_state="composed",
        brief=brief,
        current_page=page.file,
        logo_svg=logo_svg,
        logo_mark_svg=logo_mark_svg,
        images=images,
        main=main,
        sections=sections,
        recipe=page.recipe,
    )


def _destination_for_page(out: str | Path, page_file: str) -> Path:
    """Resolve ``--out`` without letting a renamed file invalidate the map."""

    path = Path(out).expanduser()
    if path.suffix.lower() in (".html", ".htm"):
        path_text = path.as_posix()
        if path_text != page_file and not path_text.endswith("/" + page_file):
            raise ValueError(
                f"{path}: composition --out file must match the BRIEF page "
                f"path suffix {page_file!r}; pass that destination or use a "
                "directory so the generator can preserve the page map/nav"
            )
        return path
    if path.suffix:
        raise ValueError(f"{path}: --out must be a directory or an .html file")
    if path.exists() and not path.is_dir():
        raise ValueError(f"{path}: --out must be a directory or an .html file")
    return path / page_file


def new_composition(
    brief_path: str | Path,
    page_file: str | Path,
    brand_path: str | Path,
    out: str | Path,
    theme: str | None = None,
    force: bool = False,
) -> Path:
    """Render one brief page and write it; return the written path."""

    brief = composition.load_brief(brief_path)
    page = composition.page_for(brief, str(page_file))
    if theme is not None and theme not in THEMES:
        raise ValueError(f"unknown theme {theme!r} (choose from {', '.join(THEMES)})")
    doc = design_md.load_design(brand_path)
    logo_svg, logo_mark_svg = _brand_logo_assets(brand_path)
    images = _brand_image_assets(brand_path)
    html = render_blueprint(
        page,
        brief,
        doc.brand,
        theme=theme,
        sections=doc.sections,
        logo_svg=logo_svg,
        logo_mark_svg=logo_mark_svg,
        images=images,
    )

    destination = _destination_for_page(out, page.file)
    if destination.exists() and not force:
        raise FileExistsError(f"refusing to overwrite {destination} without --force")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(html, encoding="utf-8")
    return destination


def new_shell(
    fmt: str,
    brand_path: str | Path,
    title: str,
    out: str | Path,
    theme: str | None = None,
    force: bool = False,
) -> Path:
    """Render an empty delivery shell and write it; return the written path."""

    if fmt not in FORMATS:
        raise ValueError(f"unknown format {fmt!r} (choose from {', '.join(FORMATS)})")
    if theme is not None and theme not in THEMES:
        raise ValueError(f"unknown theme {theme!r} (choose from {', '.join(THEMES)})")
    doc = design_md.load_design(brand_path)
    logo_svg, logo_mark_svg = _brand_logo_assets(brand_path)
    images = _brand_image_assets(brand_path)
    html = render_shell(
        fmt,
        doc.brand,
        title,
        theme=theme,
        experience="surface" if fmt == "app" else "formats",
        composition_state="shell",
        logo_svg=logo_svg,
        logo_mark_svg=logo_mark_svg,
        images=images,
        main="",
        sections=None,
    )

    destination = _destination(out, fmt)
    if destination.exists() and not force:
        raise FileExistsError(f"refusing to overwrite {destination} without --force")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(html, encoding="utf-8")
    return destination


def _replace_generated_style(html: str, needle: str, replacement: str) -> str:
    """Replace one ``<style>`` block whose content contains ``needle``."""

    pattern = re.compile(r"<style>\s*(.*?)</style>", re.S)
    found = False

    def repl(match: re.Match[str]) -> str:
        nonlocal found
        if needle not in match.group(1):
            return match.group(0)
        found = True
        return replacement

    updated = pattern.sub(repl, html)
    if not found:
        raise ValueError("page has no generated brand-engine theme block")
    return updated


_PAGE_RECIPE_RE = re.compile(r"<body\b[^>]*\bdata-recipe\s*=\s*([\"'])(.*?)\1", re.I | re.S)


def _page_recipe(html: str) -> str | None:
    """The recipe an already-rendered page was composed with, if marked.

    ``render_page`` writes it to ``<body data-recipe="...">``; the restyle path
    reads it back so a post-delivery theme swap keeps the format geometry
    instead of collapsing every page onto the brand-wide recipe.
    """

    match = _PAGE_RECIPE_RE.search(html)
    if match is None:
        return None
    recipe = match.group(2).strip()
    if not recipe:
        return None
    if recipe not in RECIPES:
        raise ValueError(
            f"unknown recipe {recipe!r} in <body data-recipe> "
            f"(choose from {', '.join(RECIPES)})"
        )
    return recipe


def restyle_html(html: str, brand: dict) -> str:
    """Replace only the generated theme/tailwind-theme blocks, keeping the body.

    This is the post-delivery adjustment path: the composed copy, sections and
    page shell stay untouched; palette, type, spacing, radius, shadow, modes and
    gradient tokens come from the current brand model. The page's recipe (read
    from ``<body data-recipe="...">``) still determines its layout geometry, so a
    report or manual keeps ``--b-container: 896px`` after the split; pages
    without the attribute fall back to the brand-wide recipe.
    """

    brand = normalize_brand(brand)
    built = render_theme(brand, _page_recipe(html))
    theme_css = _strip_css_comments(built.theme_css).strip()
    tailwind_css = _strip_css_comments(built.tailwind_theme_css).strip()

    html = _replace_generated_style(
        html, "--b-color-", f"<style>\n{theme_css}\n</style>"
    )
    tailwind = re.compile(r'<style type="text/tailwindcss">\s*.*?</style>', re.S)
    updated, count = tailwind.subn(
        lambda match: f'<style type="text/tailwindcss">\n{tailwind_css}\n</style>',
        html,
        count=1,
    )
    if count != 1:
        raise ValueError("page has no generated tailwind-theme block")
    return updated


def restyle(
    page: str | Path, brand: str | Path, out: str | Path | None = None
) -> Path:
    """Rewrite an existing generated page's theme blocks in place."""

    data = load_brand(brand)
    source = Path(page).expanduser()
    html = source.read_text(encoding="utf-8")
    updated = restyle_html(html, data)

    destination = Path(out).expanduser() if out is not None else source
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(updated, encoding="utf-8")
    return destination


def _destination(out: str | Path, fmt: str) -> Path:
    path = Path(out).expanduser()
    if path.suffix.lower() in (".html", ".htm"):
        return path
    if path.suffix:
        raise ValueError(f"{path}: --out must be a directory or an .html file")
    if path.exists() and not path.is_dir():
        raise ValueError(f"{path}: --out must be a directory or an .html file")
    return path / f"{fmt}.html"


def new_page(
    fmt: str,
    brand_path: str | Path,
    title: str,
    out: str | Path,
    theme: str | None = None,
    force: bool = False,
    brief: str | Path | None = None,
) -> Path:
    """Render and write one format; return the path of the written file.

    ``brand_path`` is a ``DESIGN.md``; its parsed brand dict and prose sections
    feed ``render_page``, so the manual can use the brand's own words. ``out``
    is an ``.html`` path or a directory (``<fmt>.html`` is written). ``brief``
    optionally points at a ``BRIEF.md`` to summarize in the manual.
    """

    if fmt not in FORMATS:
        raise ValueError(f"unknown format {fmt!r} (choose from {', '.join(FORMATS)})")
    if theme is not None and theme not in THEMES:
        raise ValueError(f"unknown theme {theme!r} (choose from {', '.join(THEMES)})")
    brief_plan = composition.load_brief(brief) if brief is not None else None
    doc = design_md.load_design(brand_path)
    logo_svg, logo_mark_svg = _brand_logo_assets(brand_path)
    images = _brand_image_assets(brand_path)
    page = render_page(
        fmt,
        doc.brand,
        title,
        theme,
        doc.sections,
        logo_svg=logo_svg,
        logo_mark_svg=logo_mark_svg,
        images=images,
        brief=brief_plan,
    )

    destination = _destination(out, fmt)
    if destination.exists() and not force:
        raise FileExistsError(f"refusing to overwrite {destination} without --force")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(page, encoding="utf-8")
    return destination


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate a branded single-file HTML starter page from DESIGN.md."
    )
    parser.add_argument("--brand", help="path to DESIGN.md (flag wins over discovery)")
    parser.add_argument(
        "--format",
        choices=FORMATS,
        help="format to generate (required unless --restyle; optional when --brief supplies it)",
    )
    parser.add_argument(
        "--title", help="page title (required unless --restyle; optional when --brief supplies it)"
    )
    parser.add_argument(
        "--out",
        required=True,
        help="output .html file (or directory to hold <format>.html); with --restyle, the page to adjust",
    )
    parser.add_argument(
        "--restyle",
        action="store_true",
        help="replace only the generated theme blocks of an existing page",
    )
    parser.add_argument("--theme", default=None, choices=THEMES)
    parser.add_argument("--force", action="store_true", help="replace an existing output file")
    parser.add_argument("--brief", default=None, help="path to BRIEF.md to assemble the page from")
    parser.add_argument("--page", default=None, help="brief page file (required when the brief has multiple pages)")
    parser.add_argument("--starter", action="store_true", help="render the full starter instead of the shell/composition")
    args = parser.parse_args(argv)

    try:
        brand_path = resolve_brand_path(args.brand)
        if brand_path is None:
            print(
                "No brand found. Pass --brand <path to DESIGN.md>, create "
                "./brand/DESIGN.md, or run discovery first (see SKILL.md, "
                "Phase 0).",
                file=sys.stderr,
            )
            return 2

        if args.restyle:
            conflicts = [
                flag
                for flag, value in (
                    ("--format", args.format),
                    ("--title", args.title),
                    ("--theme", args.theme),
                    ("--force", args.force),
                    ("--brief", args.brief),
                    ("--page", args.page),
                    ("--starter", args.starter),
                )
                if value
            ]
            if conflicts:
                print(
                    "new_page: --restyle only rewrites the generated theme blocks; "
                    f"drop {', '.join(conflicts)}. Use a normal --format run "
                    "(with --force) for a full page or a theme-mode change.",
                    file=sys.stderr,
                )
                return 2
            destination = restyle(args.out, brand_path)
            print(f"ok: {destination} (theme blocks restyled)")
            return 0

        if args.page and not args.brief:
            print(
                "new_page: --page needs --brief (it selects a page from the brief)",
                file=sys.stderr,
            )
            return 2

        if args.starter and args.brief:
            print(
                "new_page: --starter and --brief are incompatible "
                "(--starter renders the full starter; --brief assembles the composition)",
                file=sys.stderr,
            )
            return 2

        if args.brief and args.format == "brand-kit":
            print(
                "new_page: --brief with --format brand-kit is not supported; "
                "drop --brief for the full brand-kit or use a delivery format",
                file=sys.stderr,
            )
            return 2

        if args.brief and args.format == "manual":
            # The manual is the approval artifact, not a brief page: it
            # summarizes the whole brief instead of being assembled from it.
            if args.page:
                print(
                    "new_page: --page selects a page from the brief; the manual "
                    "summarizes the whole brief, so drop --page",
                    file=sys.stderr,
                )
                return 2
            if not args.title:
                print(
                    "new_page: --title is required for a manual (the brief has no "
                    "manual page to supply it)",
                    file=sys.stderr,
                )
                return 2
            destination = _destination(args.out, "manual")
            try:
                new_page(
                    "manual",
                    brand_path,
                    args.title,
                    destination,
                    theme=args.theme,
                    force=args.force,
                    brief=args.brief,
                )
            except (BrandError, FileExistsError, OSError, ValueError) as exc:
                print(f"new_page: {exc}", file=sys.stderr)
                return 2
            try:
                doc = design_md.load_design(brand_path)
            except design_md.DesignError:
                doc = None
            if doc is not None and design_md.content_row_missing(doc):
                print(
                    f"new_page: {design_md.MISSING_CONTENT_WARNING}",
                    file=sys.stderr,
                )
            theme_label = args.theme or "padrão da marca"
            print(f"ok: {destination} (manual, tema {theme_label})")
            return 0

        if args.brief:
            try:
                brief = composition.load_brief(args.brief)
            except composition.BriefError as exc:
                print(f"new_page: {exc}", file=sys.stderr)
                return 2
            if args.page:
                try:
                    page = composition.page_for(brief, args.page)
                except composition.BriefError as exc:
                    print(f"new_page: {exc}", file=sys.stderr)
                    return 2
            else:
                if len(brief.pages) != 1:
                    available = ", ".join(p.file for p in brief.pages)
                    print(
                        f"new_page: --brief has {len(brief.pages)} pages; "
                        f"pass --page with one of: {available}",
                        file=sys.stderr,
                    )
                    return 2
                page = brief.pages[0]
            if args.format and args.format != page.format:
                print(
                    f"new_page: --format {args.format!r} does not match BRIEF page "
                    f"{page.file!r} format {page.format!r}; drop --format or use "
                    f"{page.format!r}",
                    file=sys.stderr,
                )
                return 2
            if args.title and args.title != page.title:
                print(
                    f"new_page: --title {args.title!r} does not match BRIEF page "
                    f"{page.file!r} title {page.title!r}; drop --title or use "
                    "the brief title",
                    file=sys.stderr,
                )
                return 2
            try:
                destination = new_composition(
                    args.brief,
                    page.file,
                    brand_path,
                    args.out,
                    theme=args.theme,
                    force=args.force,
                )
            except (BrandError, FileExistsError, OSError, ValueError) as exc:
                print(f"new_page: {exc}", file=sys.stderr)
                return 2
            try:
                doc = design_md.load_design(brand_path)
            except design_md.DesignError:
                doc = None
            if doc is not None and design_md.content_row_missing(doc):
                print(
                    f"new_page: {design_md.MISSING_CONTENT_WARNING}",
                    file=sys.stderr,
                )
            theme_label = args.theme or "padrão da marca"
            print(f"ok: {destination} ({page.format}, tema {theme_label})")
            return 0

        if not args.format or not args.title:
            parser.error("--format and --title are required unless --restyle")

        if args.format in ("manual", "brand-kit"):
            destination = _destination(args.out, args.format)
            new_page(
                args.format,
                brand_path,
                args.title,
                destination,
                theme=args.theme,
                force=args.force,
            )
        elif args.starter:
            destination = _destination(args.out, args.format)
            new_page(
                args.format,
                brand_path,
                args.title,
                destination,
                theme=args.theme,
                force=args.force,
            )
        else:
            destination = _destination(args.out, args.format)
            new_shell(
                args.format,
                brand_path,
                args.title,
                destination,
                theme=args.theme,
                force=args.force,
            )
        try:
            doc = design_md.load_design(brand_path)
        except design_md.DesignError:
            doc = None
        if doc is not None and design_md.content_row_missing(doc):
            print(
                f"new_page: {design_md.MISSING_CONTENT_WARNING}",
                file=sys.stderr,
            )
    except (BrandError, FileExistsError, OSError, ValueError) as exc:
        print(f"new_page: {exc}", file=sys.stderr)
        return 2

    theme_label = args.theme or "padrão da marca"
    print(f"ok: {destination} ({args.format}, tema {theme_label})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
