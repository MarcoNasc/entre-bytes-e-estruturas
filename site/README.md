# Página de resultados

Fonte da página publicada no GitHub Pages (pasta `docs/`), com duas versões: a curta (`docs/index.html`) e a completa
(`docs/completo.html`). A versão curta também existe em inglês (`docs/en/index.html`).

- `conteudo/curta.md` e `conteudo/completo.md`: os textos. Marcações especiais:
  - `{{grafico:nome}}`: gráfico interativo calculado dos CSVs (`graficos.py`);
  - `{{tabela:n}}`: a tabela `n` de `dados/tabelas.json`, com gráfico interativo quando a tabela tem um;
  - `{{figura:nome}}`: ilustração em HTML (pipeline ou alinhamento, de `ilustracoes.py`);
  - `:::detalhe` ... `:::`: bloco recolhido, com o título do primeiro `###`.
- `dados/tabelas.json`: as células de cada tabela da versão completa, como aparecem na página, e o tipo de gráfico
  (intervalos, calor ou halteres).
- `dados/figuras.json`: os números das outras figuras da versão completa (matriz de confusão, curvas de treino, curvas
  ROC etc.), já agregados.
- `graficos.py`: os gráficos interativos (Plotly) calculados direto dos CSVs em `experimento/results/analises/`.
- `graficos_tabelas.py`: os gráficos de intervalos, mapa de calor e halteres, desenhados a partir das tabelas.
- `graficos_figuras.py`: os gráficos das outras figuras, desenhados a partir de `dados/figuras.json`.
- `conteudo/en/curta.md`: o texto da versão curta em inglês. Os gráficos, as tabelas e as ilustrações são os mesmos,
  traduzidos por `traducao.py` (expressões e formato dos números); um texto novo num gráfico precisa entrar lá.
- `ilustracoes.py`: as duas ilustrações (caminho pela rede e alinhamento), em HTML e CSS.
- `estilo.css` e `pagina.js`: tema, sumário lateral e desenho dos gráficos no navegador.
- `gerar.py`: monta as três páginas (os textos fixos de cada língua estão em `TEXTOS`). Uso, da raiz do repositório: `python site/gerar.py`
- `imagens_readme.py`: fotografa as ilustrações e alguns gráficos da página para as imagens do README
  (`docs/imagens/`, e `docs/imagens/en/` para o README.en.md) e gera as imagens de prévia do link. Precisa do
  Playwright e do Microsoft Edge. Uso: `python site/imagens_readme.py [pt] [en]`

Os textos, as tabelas e os números das figuras da versão completa foram extraídos uma vez do
[notebook de resultados](../experimento/analises/resultados_TCC_ransomwares.ipynb), que fica no repositório como registro do código.
