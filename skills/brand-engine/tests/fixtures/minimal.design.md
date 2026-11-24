---
version: alpha
name: Agentes
description: Sistema de marca mínimo e validado para o brand-engine v0.3.
colors:
  canvas: "#F5F5F2"
  surface: "#FFFFFF"
  ink: "#141110"
  primary: "#1D3FFF"
  accent: "#1D3FFF"
  support: "#6C7278"
  dark:
    fg: "#F2F2EE"
typography:
  display:
    fontFamily: "Instrument Sans"
    fontSize: "2.5rem"
  body:
    fontFamily: "Inter"
    fontSize: "1rem"
rounded:
  soft: 12px
spacing:
  base: 8
---

## Overview

Agentes é um sistema de marca enxuto para produtos que colocam agentes de IA
para trabalhar por pessoas e times. A interface privilegia clareza, ritmo de
leitura e confiança: muito papel claro, um azul elétrico para ação e tipografia
sem rodeios. Este documento é o estado canônico da marca: os tokens normativos
ficam no front matter YAML, a tabela abaixo registra as decisões de descoberta
e as seções de prosa explicam o porquê.

| Campo | Valor |
| --- | --- |
| Propósito | Colocar agentes de IA para trabalhar por pessoas e times, com clareza, ritmo e confiança |
| Persona | Times de produto e operações que adotam IA e precisam de interfaces sóbrias, legíveis e previsíveis |
| Território | Produtividade com agentes, simplicidade técnica e confiança; sem futurismo chamativo |
| Arquétipo | O Sábio com traço de Cuidador: explica, acolhe e não exagera |
| Atributos | claro, preciso, humano, confiável, direto |
| Idioma | `pt-BR` |
| Tema | `light, dark`; default `light` |
| Escala | base 16; ratio 1.25 |
| Unidade | `8` |
| Sombras | `soft` |
| Gradiente | `none` |
| Feedback | `auto` |
| Charts | `auto` |
| Ícones | `fluent 16` |
| Imagem | `abstract`; geometric shapes, no photography |
| Logo | `C`; Agentes; wordmark, sem símbolo figurativo |
| Tom | `structured` |
| Medida | `65ch` |
| Grid | `12` |
| Receitas | `onepage=launch`, `report=document`, `app=app`, `deck=poster`, `social=poster`, `blank=poster`, `manual=document`, `brand-kit=showcase` |
| Aceite | `false` |

## Colors

A paleta parte de um papel quente (`canvas`, `#F5F5F2`) e de uma superfície
branca (`surface`, `#FFFFFF`). O texto usa tinta quase preta (`ink`, `#141110`)
e a única cor de ação é o azul elétrico `primary` (`#1D3FFF`), reforçado por
`accent`. `support` (`#6C7278`) é um cinza neutro para bordas e metadados. Os
tokens semânticos (`fg`, `line`, `primary-hover`, feedback e charts) são
derivados pelo compilador e gravados em `tokens`; não se editam à mão.

No modo escuro, apenas os overrides vivem em `colors.dark` — por exemplo
`dark.fg` (`#F2F2EE`). O front matter guarda o default (light) no topo.

## Typography

Display usa Instrument Sans para títulos; body usa Inter para leitura. A escala
é `base: 16` com `ratio: 1.25`. Nunca se usa `max-width` para forçar quebra de
título; a medida de leitura vale só para prosa corrida.

## Layout

A unidade de espaçamento é `8`. A largura é uma decisão por seção: um hero pode
sangrar enquanto o corpo fica contido. O grid canônico tem 12 colunas e a
medida de leitura é `65ch`.

## Elevation & Depth

Sombras `soft`. Elevação comunica camadas, nunca decorra; usa-se o mínimo
necessário para separar superfícies sem criar brilho.

## Shapes

Radius `soft`. Formas acompanham a marca: cantos suaves, sem pílulas excessivas
e sem cantos totalmente quadrados nos controles.

## Motion & Micro-interaction

Movimento é curto e funcional: confirma uma ação ou guia o foco. Nada de
animação decorativa; respeita-se `prefers-reduced-motion`.

## Voice & Content Strategy

A voz fala com `você`, na segunda pessoa, sem emoji em contexto de produto.
Frases curtas, verbos no presente, sem jargão de marketing e sem inventar
números, clientes ou depoimentos.

## Components

As primitivas estáveis (botão, input, chip, ícone, tile, card, stack,
container) usam apenas tokens: controles com `min-height`, ícones com classe de
tamanho e pares espaçados por stack no pai. A folha canônica é
`components/controls.html`.

## Do's and Don'ts

- **Do:** usar `primary` apenas para ação e texto grande, e `--b-link`/`--b-fg`
  para texto corrido.
- **Do:** manter um único `h1` por página e foco visível em todos os controles.
- **Don't:** trocar hex, fonte ou radius soltos em páginas geradas.
- **Don't:** usar `margin-top` como espaçamento de par ou altura crua em
  controles.

## Iconography

Ícones da família `fluent`, 16px no mínimo e 20px como padrão, sempre como
apoio — nunca protagonistas. Grades modulares próprias; um glifo por ideia.

## Imagery

Modo `abstract`: formas geomônicas e composições limpas, sem fotografia de
banco de imagens. Tratamento sem filtros pesados; recortes consistentes.

## Logo

Variante `C` (wordmark "Agentes"), sem símbolo figurativo. Área de respiro,
tamanho mínimo e usos indevidos são documentados no manual.

## Recipes

O mapa formato → receita fica na tabela de metadados (`Receitas`). A rota
propõe; o usuário aceita, troca ou ajusta um ponto. `launch` para landing,
`document` para report/manual, `app` para o shell, `poster` para deck/social.
