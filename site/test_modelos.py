"""Testes das páginas dos modelos. Uso, da pasta site/, depois de gerar o site: python -m unittest test_modelos -v"""
import copy
import json
import re
import unittest

import explore
import gerar
import idioma
import modelos
import modelos_dados as dados


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = dados.carregar()

    def test_todo_modelo_tem_os_cinco_testes(self):
        for chave, testes in self.base.items():
            self.assertEqual(set(testes), {t for t, _ in dados.TESTES}, chave)

    def test_nomes_conhecidos(self):
        for modelo, entrada in self.base:
            self.assertIn(modelo, dados.NOMES)
            self.assertIn(entrada, dados.ENTRADAS)

    def test_rodadas(self):
        for chave, testes in self.base.items():
            for t, r in testes.items():
                esperado = 5 if chave in (("TABPFN", "bytes"), ("TABPFN", "alinhados")) and t == "rands" else 25 if t == "familias" else 20
                self.assertEqual(r["n"], esperado, (chave, t))

    def test_cabe_na_escala(self):
        """O gráfico vai de 0,5 a 1,0. Uma rodada um pouco abaixo de 0,5 é desenhada na borda (a dica mostra o valor real);
        bem abaixo, a borda esconderia demais."""
        for chave, testes in self.base.items():
            for t, r in testes.items():
                self.assertTrue(all(0.45 <= v <= 1 for v in r["valores"]), (chave, t))

    def test_confere_com_a_versao_completa(self):
        erros, conferidas = dados.conferir(self.base)
        self.assertEqual(erros, [])
        self.assertGreaterEqual(conferidas, 80)

    def test_divergencia_e_acusada(self):
        base = copy.deepcopy(self.base)
        base[("GRU", "bytes")]["2024"]["media"] += 0.002
        self.assertTrue(dados.conferir(base)[0])


class Paginas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        completa = (gerar.DOCS / "completo.html").read_text(encoding="utf-8")
        cls.ids = set(re.findall(r'id="([^"]+)"', completa))
        base = dados.carregar()
        cls.paginas = {s: modelos.pagina_modelo(gerar, s, base, cls.ids) for s in modelos.PAGINAS}

    def test_nao_carrega_o_plotly(self):
        for slug, h in self.paginas.items():
            self.assertNotIn("plot.ly", h, slug)

    def test_links_para_a_versao_completa_existem(self):
        for slug, h in self.paginas.items():
            alvos = re.findall(r'href="\.\./completo\.html#([^"]+)"', h)
            self.assertGreater(len(alvos), 3, slug)
            self.assertEqual([a for a in alvos if a not in self.ids], [], slug)

    def test_tabela_sem_javascript_tem_os_cinco_testes(self):
        for slug, h in self.paginas.items():
            tabela = re.search(r"<th>Modelo e entrada</th>.*?</table>", h, flags=re.S).group(0)
            for _, nome in dados.TESTES:
                self.assertIn(f"<th>{nome}</th>", tabela, slug)

    def test_numeros_escritos_a_mao_estao_na_versao_completa(self):
        fontes = (gerar.SITE / "conteudo" / "completo.md").read_text(encoding="utf-8")
        fontes += json.dumps(gerar.TABELAS, ensure_ascii=False)
        for slug in modelos.PAGINAS:
            texto = (gerar.SITE / "conteudo" / "modelos" / f"{slug}.md").read_text(encoding="utf-8")
            for n in re.findall(r"\d+,\d+|\d+%", texto.split("## experimentos:")[1]):
                self.assertRegex(fontes, rf"(?<!\d){re.escape(n)}(?!\d)", f"{slug}: {n}")

    def test_sem_marcacao_crua(self):
        """Nenhum asterisco do Markdown pode sobrar no texto."""
        for f in (gerar.DOCS / "modelos").glob("*.html"):
            h = re.sub(r"<(script|style)\b.*?</\1>|<[^>]+>", " ", f.read_text(encoding="utf-8"), flags=re.S)
            self.assertNotRegex(h, r"\*\w|\w\*|\{\{", f.name)

    def test_galeria_e_versao_curta(self):
        galeria = (gerar.DOCS / "modelos" / "index.html").read_text(encoding="utf-8")
        curta = (gerar.DOCS / "index.html").read_text(encoding="utf-8")
        self.assertEqual(set(re.findall(r'class="cartao" href="([a-z-]+)\.html"', galeria)), set(modelos.PAGINAS))
        self.assertEqual(len(re.findall(r'class="cartao" href="modelos/', curta)), 3)
        self.assertIn('href="modelos/index.html"', curta)

    def test_todo_modelo_tem_pagina(self):
        """Todo modelo com resultados aparece em uma página, e só em uma."""
        vistos = []
        for slug in modelos.PAGINAS:
            h = (gerar.DOCS / "modelos" / f"{slug}.html").read_text(encoding="utf-8")
            vistos += re.search(r'data-painel="desempenho" data-modelos="([^"]+)"', h)[1].split(",")
        self.assertEqual(len(vistos), len(set(vistos)))
        self.assertEqual(set(vistos), {m for m, _ in dados.carregar()})


class Explore(unittest.TestCase):
    """As páginas interativas (docs/explore/)."""
    @classmethod
    def setUpClass(cls):
        cls.ids = set(re.findall(r'id="([^"]+)"', (gerar.DOCS / "completo.html").read_text(encoding="utf-8")))
        cls.tabelas = json.loads((dados.SITE / "dados" / "tabelas.json").read_text(encoding="utf-8"))
        base = dados.carregar()
        cls.paginas = {s: explore.pagina(gerar, s, base) for s in explore.PAGINAS}

    def test_simulador_repete_os_numeros_publicados(self):
        t, linhas = explore.taxas(), {l[0]: l[1:] for l in self.tabelas[76]["linhas"]}
        nomes = {"Random Forest (campos)": "CAMPOS", "Random Forest (campos sem origem)": "CAMPOS_SEM_ORIGEM", "GRU": "GRU", "RNN": "RNN",
                 "CNN do grupo (Xception)": "XCEPTION", "HistGradientBoosting": "HIST_GB", "XGBoost": "XGBOOST",
                 "Random Forest (bytes)": "RANDOM_FOREST"}
        self.assertEqual(set(linhas), set(nomes))
        for nome, modelo in nomes.items():
            for celula, b in zip(linhas[nome], ("rands", "outras_fontes")):
                calculado = " | ".join(f"{explore.alarmes(t[b]['comum'][modelo], p):.0f}" for p in (0.01, 0.001))
                self.assertEqual(celula, calculado, (nome, b))

    def test_simulador_rigido_repete_a_deteccao_publicada(self):
        t = explore.taxas()
        linha = self.tabelas[77]["linhas"][0]
        self.assertEqual(linha[1:], [f"{100 * t[b]['rigido']['CAMPOS'][0]:.0f}%" for b in ("rands", "outras_fontes")])

    def test_ataque_sem_campos_e_igual_a_analise_publicada(self):
        a = explore.ler_json("ataque")
        with open(dados.FONTE.parent / "adulteracao_cabecalho" / "metricas_por_seed.csv", encoding="utf-8", newline="") as f:
            for l in explore.csv.DictReader(f):
                if (l["seed"], l["set"], l["group"]) == ("42", "interno", "nenhum"):
                    self.assertAlmostEqual(a["modelos"][l["model"]]["media"][0], 100 * float(l["recall"]), delta=0.051)
        for m in a["modelos"].values():
            self.assertEqual([len(m["media"]), len(m["melhor"]), len(m["arquivo"][63])], [64, 64, 20])
            self.assertTrue(all(b <= x for b, x in zip(m["melhor"], m["media"])))

    def test_links_para_a_versao_completa(self):
        for slug, h in self.paginas.items():
            for ancora in re.findall(r'completo\.html#([^"]+)"', h):
                self.assertIn(ancora, self.ids, slug)

    def test_o_jogo_tem_as_duas_classes(self):
        classes = [a["ransomware"] for a in explore.ler_json("jogo")["arquivos"]]
        self.assertEqual(len(classes), 10)
        self.assertTrue(0 < sum(classes) < 10)

    def test_datas_e_protecoes(self):
        self.assertEqual(explore.data(0), "01/01/1970")
        self.assertIn("no futuro", explore.data(3559674200))
        self.assertEqual(explore.protecoes(0x4140), "ASLR, DEP, CFG")
        self.assertEqual(explore.protecoes(0), "nenhuma")


def texto_visivel(h):
    """O que o leitor vê, mais as descrições para leitor de tela e as dicas; sem scripts, sem dados e sem o link para o português."""
    atributos = re.findall(r'(?:aria-label|data-dica|title|alt)="([^"]*)"', re.sub(r'<a class="lingua".*?</a>', "", h))
    h = re.sub(r"<(script|style)\b.*?</\1>|<i lang=\"pt-BR\">.*?</i>|<a class=\"lingua\".*?</a>|<[^>]+>", " ", h, flags=re.S)
    return h + " " + " ".join(atributos)


def numeros(texto, lingua):
    """Os números do texto, todos escritos do mesmo jeito. Datas ficam de fora, porque a ordem muda."""
    texto = re.sub(r"\d\d/\d\d/\d{4}|[A-Z][a-z]{2} \d{1,2}, \d{4}", " ", texto)
    milhar, decimal = (".", ",") if lingua == "pt" else (",", ".")
    # 1.024 é mil e vinte e quatro em português; versões como 14.0 têm ponto nas duas línguas
    achados = re.findall(r"\d+(?:[.,]\d+)*", texto)
    return sorted(re.sub(rf"(?<=\d){re.escape(milhar)}(?=\d{{3}}(?!\d))", "", a).replace(decimal, ".") for a in achados)


class Ingles(unittest.TestCase):
    """As páginas em inglês dizem o mesmo que as em português, com os mesmos números (a curta tem textos um pouco diferentes)."""
    @classmethod
    def setUpClass(cls):
        nomes = [("modelos", s) for s in modelos.PAGINAS + ["index"]] + [("explore", s) for s in explore.PAGINAS + ["index"]]
        caminhos = [tuple(idioma.arquivo(secao, nome, lingua) for lingua in ("pt", "en")) for secao, nome in nomes]
        cls.pares = {}
        for pt, en in caminhos + [tuple(idioma.COMPLETA.values())]:
            cls.pares[pt, en] = [(gerar.DOCS / p).read_text(encoding="utf-8") for p in (pt, en)]

    def test_mesmos_numeros(self):
        for (pt, en), (a, b) in self.pares.items():
            self.assertEqual(numeros(texto_visivel(a), "pt"), numeros(texto_visivel(b), "en"), en)

    def test_sem_restos_de_portugues(self):
        for (_, en), (_, h) in self.pares.items():
            texto = texto_visivel(h)
            self.assertEqual(re.findall(r"\b\w*[ãõçáéíóúâêô]\w*\b", re.sub("Aurélio|Júnior|Pará", "", texto)), [], en)     # nomes próprios do rodapé
            self.assertEqual(re.findall(r"\b(?:não|uma|dos|das|para|com|campos|rodadas|modelos|arquivo|detectado|acertou|permutadas|embaralhados|alinhad[ao]s?|treino|ajustado)\b", texto), [], en)
            self.assertEqual(re.findall(r"(?<![\d,])\d{1,2},\d{1,2}(?!\d)", texto), [], en)      # vírgula decimal

    def test_dados_dos_scripts_em_ingles(self):
        textos = [(gerar.DOCS / "en" / "models" / "dados.js").read_text(encoding="utf-8")]
        textos += re.findall(r'<script type="application/json"[^>]*>(.*?)</script>', "".join(b for _, b in self.pares.values()), flags=re.S)
        self.assertGreater(len(textos), 5)
        for t in textos:
            self.assertEqual(re.findall(r"\w*[ãõçáéíóúâêô]\w*", t), [])

    def test_graficos_da_versao_completa(self):
        """Os textos dos gráficos: nada em português, e os mesmos números nas duas línguas."""
        def textos(o, chave=None):
            if isinstance(o, dict):
                return [s for k, v in o.items() for s in textos(v, k)]
            if isinstance(o, list):
                return [s for v in o for s in textos(v, chave)]
            return [re.sub(r"</?[a-zA-Z][^>]*>", " ", o)] if isinstance(o, str) and chave not in ("bdata", "family", "legendgroup") and not o.startswith("rgb") else []
        pt, en = ([textos(json.loads(s)) for s in re.findall(r'<script type="application/json">(.*?)</script>', h, flags=re.S)]
                  for h in self.pares[tuple(idioma.COMPLETA.values())])
        self.assertEqual(len(pt), len(en))
        self.assertGreater(len(pt), 60)
        restos = r"[ãõçáéíóúâêô]|\b(?:de|da|das|com|em|sem|campos|bytes crus|treino|teste|coleta|melhor|arquivos?|ataque|fora|pontos?|meta|limiar)\b"
        for a, b in zip(pt, en):
            self.assertEqual([s for s in b if re.search(restos, s)], [])
            self.assertEqual(numeros(" ".join(a), "pt"), numeros(" ".join(b), "en"))

    def test_links_para_a_versao_completa_em_ingles(self):
        ids = set(re.findall(r'id="([^"]+)"', self.pares[tuple(idioma.COMPLETA.values())][1]))
        paginas = {en: h for (_, en), (_, h) in self.pares.items()}
        paginas["en/index.html"] = (gerar.DOCS / "en" / "index.html").read_text(encoding="utf-8")
        for en, h in paginas.items():
            self.assertEqual(re.findall(r'completo\.html#', h), [], en)
            self.assertEqual([a for a in re.findall(r'full\.html#([^"]+)"', h) if a not in ids], [], en)

    def test_frases_dos_scripts_tem_traducao(self):
        frases = idioma.frases_dos_scripts()
        self.assertGreater(len(frases), 60)
        for f in frases:
            self.assertIn(f, idioma.TEXTOS)
            self.assertEqual(set(re.findall(r"\{\d\}", f)) >= set(re.findall(r"\{\d\}", idioma.TEXTOS[f])), True, f)

    def test_scripts_sem_frase_fora_do_T(self):
        """Uma frase com acento fora de T(...) ficaria em português nas duas línguas."""
        for nome in ("modelos.js", "explore.js", "viagem.js"):
            codigo = re.sub(r"(?m)(?:^|\s)//.*$", "", (gerar.SITE / nome).read_text(encoding="utf-8"))
            codigo = re.sub(r'\bT\("(?:[^"\\]|\\.)*"', "", codigo)
            self.assertEqual(re.findall(r'"[^"\n]*[ãõçáéíóúâêô][^"\n]*"', codigo), [], nome)

    def test_cada_pagina_aponta_para_o_seu_par(self):
        for (pt, en), paginas in self.pares.items():
            for h in paginas:
                for lingua, caminho in (("pt-BR", pt), ("en", en)):
                    self.assertIn(f'hreflang="{lingua}" href="{gerar.SITE_URL}{caminho.removesuffix("index.html")}"', h)
            self.assertEqual((idioma.par(pt), idioma.par(en)), (en, pt))

    def test_versao_curta_tem_os_modelos_e_os_convites(self):
        curta = (gerar.DOCS / "en" / "index.html").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(r'class="cartao" href="models/', curta)), 3)
        self.assertEqual({idioma.slug(s, "en") for s in explore.PAGINAS}, set(re.findall(r'href="explore/([a-z]+)\.html"', curta)) - {"index"})


if __name__ == "__main__":
    unittest.main()
