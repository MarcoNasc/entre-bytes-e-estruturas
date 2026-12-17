# Página de resultados

Fonte da página publicada no GitHub Pages (pasta `docs/`).

- `conteudo/curta.md`: texto da versão curta. `{{grafico:nome}}` insere um gráfico interativo e `{{figura:nome}}`, uma
  ilustração.
- `graficos.py`: os gráficos interativos (Plotly), calculados direto dos CSVs em `experimento/results/analises/`.
- `estilo.css` e `pagina.js`: tema e desenho dos gráficos no navegador.
- `gerar.py`: monta `docs/index.html`. Uso, da raiz do repositório: `python site/gerar.py`

A versão completa (`docs/completo.html`) foi exportada do notebook de resultados e ainda não passou para este formato.
