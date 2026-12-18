# Página de resultados

Fonte da página publicada no GitHub Pages (pasta `docs/`), com duas versões: a curta (`docs/index.html`) e a completa
(`docs/completo.html`), mais as páginas dos modelos e as interativas. Todas existem também em inglês, em `docs/en/` (a completa é
`docs/en/full.html`).

- `conteudo/curta.md` e `conteudo/completo.md`: os textos. Marcações especiais:
  - `{{grafico:nome}}`: gráfico interativo calculado dos CSVs (`graficos.py`);
  - `{{tabela:n}}`: a tabela `n` de `dados/tabelas.json`, com gráfico interativo quando a tabela tem um;
  - `{{figura:nome}}`: ilustração em HTML (pipeline ou alinhamento, de `ilustracoes.py`);
  - `{{modelos}}` e `{{explore:nome}}`: os cartões dos modelos e o convite para uma página interativa, só na versão curta;
  - `:::detalhe` ... `:::`: bloco recolhido, com o título do primeiro `###`.
- `dados/tabelas.json`: as células de cada tabela da versão completa, como aparecem na página, e o tipo de gráfico
  (intervalos, calor ou halteres).
- `dados/figuras.json`: os números das outras figuras da versão completa (matriz de confusão, curvas de treino, curvas
  ROC etc.), já agregados.
- `graficos.py`: os gráficos interativos (Plotly) calculados direto dos CSVs em `experimento/results/analises/`.
- `graficos_tabelas.py`: os gráficos de intervalos, mapa de calor e halteres, desenhados a partir das tabelas.
- `graficos_figuras.py`: os gráficos das outras figuras, desenhados a partir de `dados/figuras.json`.
- `conteudo/en/curta.md` e `conteudo/en/completo.md`: os textos das duas versões em inglês. Os gráficos, as tabelas e as
  ilustrações são os mesmos, traduzidos por `traducao.py` (expressões e formato dos números); um texto novo num gráfico ou numa
  tabela precisa entrar lá. As duas completas têm os mesmos títulos, na mesma ordem: nos textos em inglês, os links para ela usam
  a âncora em português (`completo.html#...`), e o gerador troca pela da página em inglês.
- `ilustracoes.py`: as duas ilustrações (caminho pela rede e alinhamento), em HTML e CSS.
- `modelos.py`, `modelos_dados.py`, `modelos_leituras.py`, `modelos_miniaturas.py`, `modelos.js`, `modelos.css` e `miniaturas.js`:
  as páginas dos modelos (`docs/modelos/`), com os textos em `conteudo/modelos/`. Os dados vêm de
  `experimento/analises/dados_site_modelos.py`.
- `explore.py`, `explore.js` e `explore.css`: as páginas interativas (`docs/explore/`), com os textos em `conteudo/explore/`. Os dados
  vêm de `experimento/analises/dados_site_explore.py`.
- `viagem.js`: o desenho da viagem do arquivo, usado na página da viagem e na abertura da página inicial, que passa uma vez pelas
  quatro etapas. Os textos da abertura ficam no cabeçalho de `conteudo/curta.md` e de `conteudo/en/curta.md` (`previa`).
- `idioma.py`: as duas línguas dessas páginas. Os textos longos em inglês ficam em `conteudo/en/modelos/` e `conteudo/en/explore/`; os
  curtos, escritos em português no Python (`t("...")`) e nos scripts (`T("...")`), têm a tradução em `TEXTOS`. Uma frase sem tradução
  interrompe a geração. As duas línguas usam os mesmos scripts e estilos; `docs/en/textos.js` é gerado.
- `test_modelos.py`: testes dessas páginas. Uso, da pasta `site/`, depois de gerar: `python -m unittest test_modelos`
- `estilo.css` e `pagina.js`: tema, sumário lateral e desenho dos gráficos no navegador. O tema é escuro ou claro, em bege e tons terrosos (botão no topo;
  sem escolha salva, segue o sistema). Os gráficos saem do gerador nas cores do escuro, e `pagina.js` troca cada cor pela
  equivalente no claro (`CLARAS`): uma cor nova num gráfico precisa entrar lá.
- `gerar.py`: monta todas as páginas (os textos fixos de cada língua estão em `TEXTOS`). Uso, da raiz do repositório: `python site/gerar.py`
- `imagens_readme.py`: fotografa as ilustrações e alguns gráficos da página para as imagens do README
  (`docs/imagens/`, e `docs/imagens/en/` para o README.en.md) e gera as imagens de prévia do link. Precisa do
  Playwright e do Microsoft Edge. Uso: `python site/imagens_readme.py [pt] [en]`

Os textos, as tabelas e os números das figuras da versão completa foram extraídos uma vez do
[notebook de resultados](../experimento/analises/resultados_TCC_ransomwares.ipynb), que fica no repositório como registro do código.
