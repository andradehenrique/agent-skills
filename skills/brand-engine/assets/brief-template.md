# BRIEF — plano de experiência

[placeholder — uma linha que liga a marca à experiência. O `DESIGN.md` continua
sendo o estado canônico da marca; este documento descreve páginas, blocos,
conteúdo e aceite, sem duplicar tokens.]

## Tipo

[placeholder — `formats`, `surface` ou `application`. `formats` é uma entrega
de um ou mais formatos; `surface` é uma tela de produto (dashboard ou painel
operacional); `application` é uma experiência de produto com fluxos e
múltiplas views/páginas. O bloco YAML abaixo repete o tipo em `type`.]

## Público

[placeholder — quem usa, em que contexto e com que frequência.]

## Jobs

[placeholder — o que cada pessoa precisa resolver e como sabe que deu certo.]

## Proposição

[placeholder — uma frase; liga a marca à experiência.]

## Mapa de páginas

Para cada página, informe `role`, `format`, `file`, `title`, `nav`, `blocks`,
`interactions` e, opcionalmente, `recipe` e `content`. O `role` decide o shell,
o chrome, o container e os scripts; o `format` decide a gramática base; o
`recipe` só sobrescreve o default do formato. `content` é um mapa bloco → textos
(`content[bloco][slot]`); sem ele, o bloco sai como scaffold de tokens para o
agente preencher. Use cada nome de bloco no máximo uma vez por página: blocos
possuem IDs estáveis e nomes duplicados são rejeitados. Para uma variação
handwritten, use o sentinela `custom`; ele gera um wrapper com
`data-scaffold="custom"` até você substituir o HTML. O campo opcional
`signature`, no nível superior do YAML, carrega a assinatura real que o manual
renderiza; formato e receita são apenas informações de enquadramento.

- `role`: `landing`, `app`, `deck`, `report`, `social` ou `surface`.
- `format`: `onepage`, `app`, `deck`, `report`, `social` ou `blank`.
- `file`: caminho relativo e normalizado (por exemplo, `index.html` ou
  `app/ordem.html`); nunca absoluto e nunca começando com `..`.
- `nav`: rótulo curto do link no chrome compartilhado; `title` é o `<title>` e
  o `h1` quando o bloco não define outro.

```yaml
type: application
signature: "Board de quadras com faixas de turno e conflito visível"
pages:
  - role: landing
    format: onepage
    file: index.html
    title: "Despacho sem planilha"
    nav: Início
    blocks: [hero-split, proof, steps, cta]
    content:
      hero-split:
        eyebrow: "Operação de campo"
        body: "A operação inteira em uma tela."
        primary: "Abrir o app"
        primary_href: "app/index.html"
        secondary: "Ver o método"
        secondary_href: "#como-funciona"
      proof:
        title: "O dia inteiro em números"
  - role: app
    format: app
    file: app/index.html
    title: "Despacho do dia"
    nav: Despacho
    blocks: [app-board, app-states]
    interactions: [assign-crew, change-status, filter-turn]
```

Para entregas só de formatos, o BRIEF pode ser curto: uma tabela
`Formato | Job | Anatomia | Assinatura | Interação` e um bloco YAML com
`type: formats` bastam.

## Assinatura

[placeholder — o gesto de layout ou interação que só esta marca teria; não é
decoração. A assinatura precisa aparecer na página, não só aqui.]

## Fluxos

[placeholder — passos de cada fluxo principal, com estado inicial e resultado.
Uma application exige pelo menos dois fluxos reais e três páginas/views.]

## Conteúdo

[placeholder — demo/real, dados fictícios, imagens e créditos. Indique o que é
conteúdo real e o que é demonstração; não invente números, clientes ou
depoimentos.]

## Critérios de aceite

[placeholder — links entre páginas, views, fluxos, 375/1440 sem scroll
horizontal, navegação por teclado, light/dark quando a marca tiver os dois
modos, e checker/lint sem erros.]
