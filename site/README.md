# Página de resultados

Fonte da página publicada no GitHub Pages (pasta `docs/`), com duas versões: a curta (`docs/index.html`) e a completa
(`docs/completo.html`).

- `conteudo/curta.md` e `conteudo/completo.md`: os textos. Marcações especiais:
  - `{{grafico:nome}}`: gráfico interativo calculado dos CSVs (`graficos.py`);
  - `{{tabela:n}}`: a tabela `n` de `dados/tabelas.json`, com gráfico interativo quando a tabela tem um;
  - `{{figura:nome}}`: ilustração (pipeline ou alinhamento) ou figura de `figuras/`;
  - `:::detalhe` ... `:::`: bloco recolhido, com o título do primeiro `###`.
- `dados/tabelas.json`: as células de cada tabela da versão completa, como aparecem na página, e o tipo de gráfico
  (intervalos, calor ou halteres).
- `figuras/completo/`: as figuras da versão completa que não viraram gráfico interativo.
- `graficos.py`: os gráficos interativos (Plotly) calculados direto dos CSVs em `experimento/results/analises/`.
- `graficos_tabelas.py`: os gráficos de intervalos, mapa de calor e halteres, desenhados a partir das tabelas.
- `estilo.css` e `pagina.js`: tema, sumário lateral e desenho dos gráficos no navegador.
- `gerar.py`: monta as duas páginas. Uso, da raiz do repositório: `python site/gerar.py`

Os textos, as tabelas e as figuras da versão completa foram extraídos uma vez do
[notebook de resultados](../experimento/analises/resultados_TCC_ransomwares.ipynb), que continua sendo a referência.
