"""Reúne os números que as páginas dos modelos do site mostram. Não cria resultado novo: o único treino é o da floresta
da seed 42, que não tinha sido salva, e ele precisa repetir as previsões gravadas.

Saídas em results/analises/site_modelos/:
  rodadas.csv     acurácia balanceada por rodada: modelo, entrada, teste, rodada, acuracia_balanceada, analise
  leituras.json   a RNN, a GRU e a LSTM salvas (A21, seed 42) lendo dois arquivos do teste, bloco a bloco
  leitura_cnn.json        a CNN pequena salva (A21, seed 42) com os mesmos dois arquivos, camada a camada
  leitura_floresta.json   o Random Forest com campos (A11, seed 42) com os mesmos dois arquivos, árvore a árvore

rodadas.csv usa as métricas por rodada já gravadas e, onde só havia a média, as previsões em parciais/. Quando um modelo
foi treinado em mais de uma análise, vale a fonte das tabelas comparativas da monografia (bytes crus: A21, A9 e A5).
O script para se alguma média diferir do resumo da análise de origem.

Os dois arquivos de leituras.json são, em cada classe, o do teste da seed 42 com a probabilidade mais próxima da mediana
da GRU. A regra é fixa para não escolher o exemplo mais bonito.

Uso (a partir de experimento/, ambiente torch):
    python analises/dados_site_modelos.py
"""

import base64
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.ensemble import RandomForestClassifier

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.alinhamento_pe import balanced_accuracy  # noqa: E402
from analises.teste_estatistico import SEEDS  # noqa: E402
from analises.teste_externo_2024 import load_external as load_2024  # noqa: E402
from analises.testes_externos import load_external, test_sets  # noqa: E402
from analises.vieses_redes import DATA_PATH, MODEL_CONFIG  # noqa: E402
from src.dataset import load_csv_dataset, split_dataset  # noqa: E402
from src.models import build_model  # noqa: E402
from src.pe_fields import REGIONS, byte_map, decode_fields, layout  # noqa: E402

RESULTS = EXPERIMENT_DIR / "results" / "analises"
OUTPUT_DIR = RESULTS / "site_modelos"
WEIGHTS_DIR = EXPERIMENT_DIR / "models" / "testes_externos"
COLUMNS = ["modelo", "entrada", "teste", "rodada", "acuracia_balanceada", "analise"]
TESTS = ["mesma_coleta", "familias", "2024", "rands", "outras_fontes"]
TOLERANCE = 1e-6

RECURRENT = ["RNN", "LSTM", "GRU", "BILSTM", "BIGRU", "IRNN", "TRANSFORMER"]
HYBRIDS = ["CONV_RNN", "CONV_LSTM", "CONV_GRU", "CNN+RNN", "CNN+LSTM", "CNN+GRU"]

# Previsões salvas no formato [teste interno, 2024, externos]: pasta, arquivo, análise e {modelo no arquivo: (modelo, entrada)}
PREDICTIONS = [
    ("alinhamento_pe", "{}.npz", "A39", {"RF_ALINHADO": ("RANDOM_FOREST", "alinhados"),
                                         "XGB_ALINHADO": ("XGBOOST", "alinhados")}),
    ("recorrentes_alinhadas", "{}.npz", "A43", {"RNN_ALINHADO": ("RNN", "alinhados"), "GRU_ALINHADO": ("GRU", "alinhados")}),
    # A CNN 2D da A46 é a CNN pequena da A16, treinada de novo: com bytes crus vale a A16/A21, como na monografia.
    ("cnn_formato", "{}.npz", "A46", {"CNN1D_BYTES": ("CNN_1D", "bytes"), "CNN1D_ALINHADO": ("CNN_1D", "alinhados"),
                                      "CNN2D_ALINHADO": ("CNN_PEQUENA", "alinhados")}),
    ("recorrentes_campos", "{}.npz", "A44", {"RNN_CAMPOS": ("RNN", "sequencia"), "GRU_CAMPOS": ("GRU", "sequencia")}),
    ("mlp_campos", "{}.npz", "A40", {"MLP_CAMPOS": ("MLP", "campos")}),
    ("algoritmos_campos", "classicos_{}.npz", "A35", {
        "CAMPOS": ("RANDOM_FOREST", "campos"), "XGB_CAMPOS": ("XGBOOST", "campos"), "HGB_CAMPOS": ("HIST_GB", "campos"),
        "LOGREG_CAMPOS": ("LOGREG", "campos"), "KNN1_CAMPOS": ("KNN_1", "campos"), "KNN5_CAMPOS": ("KNN_5", "campos")}),
    ("algoritmos_campos", "fundacao_{}.npz", "A35", {"TABPFN_CAMPOS": ("TABPFN", "campos"),
                                                     "TABICL_CAMPOS": ("TABICL", "campos")}),
]
# Nomes usados em familias_restantes (A47) para as mesmas combinações
FAMILY_NAMES = {"RF_ALINHADO": ("RANDOM_FOREST", "alinhados"), "XGB_ALINHADO": ("XGBOOST", "alinhados"),
                "RNN_ALINHADO": ("RNN", "alinhados"), "GRU_ALINHADO": ("GRU", "alinhados"),
                "CNN1D_BYTES": ("CNN_1D", "bytes"), "CNN1D_ALINHADO": ("CNN_1D", "alinhados"),
                "CNN2D_ALINHADO": ("CNN_PEQUENA", "alinhados"),
                "RNN_SEQ_CAMPOS": ("RNN", "sequencia"), "GRU_SEQ_CAMPOS": ("GRU", "sequencia"),
                "MLP_CAMPOS": ("MLP", "campos"), "CAMPOS": ("RANDOM_FOREST", "campos"), "XGB_CAMPOS": ("XGBOOST", "campos"),
                "HGB_CAMPOS": ("HIST_GB", "campos"), "LOGREG_CAMPOS": ("LOGREG", "campos"), "KNN1_CAMPOS": ("KNN_1", "campos"),
                "KNN5_CAMPOS": ("KNN_5", "campos"), "TABPFN_CAMPOS": ("TABPFN", "campos"), "TABICL_CAMPOS": ("TABICL", "campos"),
                "XGBOOST": ("XGBOOST", "bytes"), "HIST_GB": ("HIST_GB", "bytes"), "KNN_1": ("KNN_1", "bytes"),
                "KNN_5": ("KNN_5", "bytes"), "TABPFN": ("TABPFN", "bytes"), "TABICL": ("TABICL", "bytes")}

# Análises feitas para o site (A51 a A53), que já gravam as métricas por rodada dos cinco testes: pasta -> {nome: (modelo, entrada)}
SITE_ONLY = {
    "alinhamento_restantes": ("A51", {"LOGREG_ALINHADO": ("LOGREG", "alinhados"), "HGB_ALINHADO": ("HIST_GB", "alinhados"),
                                      "KNN1_ALINHADO": ("KNN_1", "alinhados"), "KNN5_ALINHADO": ("KNN_5", "alinhados"),
                                      "MLP_ALINHADO": ("MLP", "alinhados"), "MLP_BYTES": ("MLP", "bytes")}),
    "alinhamento_redes": ("A52", {f"{m}_ALINHADO": (m, "alinhados") for m in [
        "LSTM", "BILSTM", "BIGRU", "IRNN", "TRANSFORMER", "XCEPTION", *HYBRIDS]}),
    "alinhamento_fundacao": ("A53", {"TABPFN_ALINHADO": ("TABPFN", "alinhados"), "TABICL_ALINHADO": ("TABICL", "alinhados")}),
}


def frame(table, round_column, model, test, analysis, input_name="bytes"):
    return pd.DataFrame({"modelo": model, "entrada": input_name, "teste": test, "rodada": table[round_column].astype(str),
                         "acuracia_balanceada": table.balanced_accuracy.astype(float), "analise": analysis})


def from_metrics():
    """Modelos sobre bytes crus e famílias: as métricas por rodada já estão em CSV."""
    external = pd.read_csv(RESULTS / "testes_externos" / "tabelas" / "metricas_por_seed.csv")
    t2024 = pd.read_csv(RESULTS / "teste_externo_2024" / "metricas_por_seed.csv")
    families = pd.read_csv(RESULTS / "novas_arquiteturas" / "metricas_por_rodada.csv")
    families = families[families.protocol == "familia"]
    small = pd.read_csv(RESULTS / "cnn_pequena" / "metricas_por_rodada.csv")
    hybrid = pd.read_csv(RESULTS / "combinacoes_cnn_rnn" / "metricas_por_rodada.csv")
    classic = pd.read_csv(RESULTS / "modelos_classicos" / "metricas_por_rodada.csv")
    remaining = pd.read_csv(RESULTS / "familias_restantes" / "metricas_por_rodada.csv")
    parts = []

    for model in RECURRENT + ["LOGREG", "RANDOM_FOREST", "XCEPTION", "CNN_PEQUENA"] + HYBRIDS:
        for source, test in [("interno", "mesma_coleta"), ("rands", "rands"), ("outras_fontes", "outras_fontes")]:
            parts.append(frame(external[(external.model == model) & (external.set == source)], "seed", model, test, "A21"))
    for model in RECURRENT + ["LOGREG", "RANDOM_FOREST"]:
        parts.append(frame(t2024[(t2024.model == model) & (t2024.set == "externo")], "seed", model, "2024", "A9"))
        analysis = "A5" if model in ("RNN", "LSTM", "GRU", "LOGREG", "RANDOM_FOREST") else "A7"
        parts.append(frame(families[families.model == model], "round", model, "familias", analysis))
    for table, models, analysis in [(small, ["XCEPTION"], "A14"), (small, ["CNN_PEQUENA"], "A16"), (hybrid, HYBRIDS, "A15")]:
        for model in models:
            rows = table[table.model == model]
            parts.append(frame(rows[rows.scenario == "familia_tcc"], "round", model, "familias", analysis))
            parts.append(frame(rows[(rows.scenario == "principal_tcc") & (rows.set == "externo")], "round", model, "2024", analysis))
    for model in ["XGBOOST", "HIST_GB", "KNN_1", "KNN_5", "TABPFN", "TABICL"]:
        for test in ["mesma_coleta", "2024", "rands", "outras_fontes"]:
            parts.append(frame(classic[(classic.model == model) & (classic.protocol == test)], "seed", model, test,
                               "A33" if test in ("mesma_coleta", "2024") or model.startswith("TAB") else "A34"))
    for name, (model, input_name) in FAMILY_NAMES.items():
        parts.append(frame(remaining[remaining.model == name], "round", model, "familias", "A47", input_name))
    return parts


def from_predictions(features, labels):
    """Entradas alinhadas, campos e campos em sequência: calcula a métrica por rodada das previsões salvas."""
    _, y24, info24 = load_2024(features)
    _, info = load_external()
    index = np.arange(len(labels)).reshape(-1, 1)
    y_test = {s: split_dataset(index, labels, random_state=s).y_test for s in SEEDS}
    rows = []
    for folder, pattern, analysis, models in PREDICTIONS:
        for seed in SEEDS:
            saved = np.load(RESULTS / folder / "parciais" / pattern.format(seed))
            y = y_test[seed]
            for name, (model, input_name) in models.items():
                p = saved[name]
                assert len(p) == len(y) + len(y24) + len(info), (folder, seed, name, len(p))
                external = p[len(y) + len(y24):]
                values = {"mesma_coleta": balanced_accuracy(y, p[:len(y)]),
                          "2024": balanced_accuracy(y24, p[len(y):len(y) + len(y24)])}
                for test, (positive, negative) in test_sets(info).items():
                    i = np.r_[positive, negative]
                    values[test] = balanced_accuracy(info.label.to_numpy()[i], external[i])
                rows += [dict(zip(COLUMNS, (model, input_name, t, str(seed), v, analysis))) for t, v in values.items()]
    return [pd.DataFrame(rows)]


def from_site_only():
    parts = []
    for folder, (analysis, models) in SITE_ONLY.items():
        table = pd.read_csv(RESULTS / folder / "metricas_por_rodada.csv", dtype={"rodada": str})
        for name, (model, input_name) in models.items():
            for test in TESTS:
                parts.append(frame(table[(table.model == name) & (table.teste == test)], "rodada", model, test, analysis, input_name))
    return parts


def check(table):
    """Compara as médias com os resumos das análises de origem."""
    mean = table.groupby(["modelo", "entrada", "teste"]).acuracia_balanceada.mean()
    failures = []

    def compare(origin, key, expected, tolerance=TOLERANCE):
        if abs(mean[key] - expected) > tolerance:
            failures.append(f"{origin} {key}: {mean[key]:.6f} x {expected:.6f}")

    for folder, _, _, models in PREDICTIONS:
        if folder == "algoritmos_campos":
            continue
        summary = pd.read_csv(RESULTS / folder / "resumo.csv", index_col=0)
        for name, (model, input_name) in models.items():
            for test in ["mesma_coleta", "2024", "rands", "outras_fontes"]:
                compare(folder, (model, input_name, test), summary.loc[name, test])
    boot = pd.read_csv(RESULTS / "algoritmos_campos" / "intervalos_bootstrap.csv")
    boot = boot[boot.family == "modelo"].set_index(["item", "set"]).value
    internal = pd.read_csv(RESULTS / "algoritmos_campos" / "mesma_coleta_por_seed.csv").groupby("model").balanced_accuracy.mean()
    for name, (model, input_name) in {**PREDICTIONS[-2][3], **PREDICTIONS[-1][3]}.items():
        compare("algoritmos_campos", (model, input_name, "mesma_coleta"), internal[name])
        for test in ["2024", "rands", "outras_fontes"]:
            compare("algoritmos_campos", (model, input_name, test), boot[(name, test)])
    remaining = pd.read_csv(RESULTS / "familias_restantes" / "metricas_por_rodada.csv").groupby("model").balanced_accuracy.mean()
    for name in ["RNN", "LSTM", "GRU", "LOGREG", "RANDOM_FOREST"]:
        compare("familias_restantes", (name, "bytes", "familias"), remaining[name])
    if failures:
        raise SystemExit("Médias que não conferem:\n  " + "\n  ".join(failures))

    missing = [(m, e, t) for (m, e) in {(m, e) for m, e, _ in mean.index} for t in TESTS if (m, e, t) not in mean.index]
    if missing:
        raise SystemExit(f"Combinações sem número: {missing}")
    if table.duplicated(["modelo", "entrada", "teste", "rodada"]).any() or table.acuracia_balanceada.isna().any():
        raise SystemExit("Há rodadas repetidas ou vazias.")


def readings(features, labels):
    """O voto de cada passo e a memória das redes salvas, para dois arquivos do teste da seed 42."""
    test = split_dataset(np.arange(len(labels)).reshape(-1, 1), labels, random_state=42).x_test[:, 0]
    x, y = torch.tensor(features[test].astype(np.int64)), labels[test]
    out, chosen = {"seed": 42, "regioes": REGIONS, "arquivos": {}, "modelos": {}}, None
    for name in ["gru", "lstm", "rnn"]:  # a GRU primeiro: é ela que define os dois arquivos
        model = build_model(name, **MODEL_CONFIG)
        model.load_state_dict(torch.load(WEIGHTS_DIR / f"42_{name}.pt", map_location="cpu", weights_only=True))
        model.eval()
        with torch.no_grad():
            probability = torch.sigmoid(model(x)).numpy()
            memory = model.encode(model.embedding(x).reshape(len(x), 64, -1))
            votes = (memory @ model.classifier.weight[0] + model.classifier.bias[0]).numpy()
        saved = np.load(RESULTS / "testes_externos" / "parciais" / f"42_{name.upper()}.npy")[:len(test)]
        assert ((probability >= 0.5) == (saved >= 0.5)).all(), f"{name}: decisão diferente da previsão salva"
        cumulative = 1 / (1 + np.exp(-np.cumsum(votes, axis=1) / np.arange(1, 65)))
        assert np.abs(cumulative[:, -1] - probability).max() < 1e-5, f"{name}: a curva não termina na probabilidade do modelo"

        if chosen is None:
            chosen = {}
            for key, label in [("ransomware", 1), ("legitimo", 0)]:
                members = np.flatnonzero(y == label)
                chosen[key] = int(members[np.argmin(np.abs(probability[members] - np.median(probability[members])))])
                b = features[test[chosen[key]]]
                region, _ = byte_map(b)
                out["arquivos"][key] = {"bytes": b.tobytes().hex(), "pe": int(layout(b)["pe"]),
                                        "regiao": "".join(str(int(r)) for r in region)}
        out["modelos"][name.upper()] = {"arquivos_no_teste": len(test), **{key: {
            "votos": [round(float(v), 3) for v in votes[i]],
            "probabilidade": [round(float(v), 4) for v in cumulative[i]],
            # memória de -1 a 1 em um byte por unidade, 64 unidades por passo
            "memoria": base64.b64encode(np.clip(np.round((memory[i].numpy() + 1) * 127.5), 0, 255).astype(np.uint8)
                                        .tobytes()).decode()} for key, i in chosen.items()}}
    return out


def encode(values):
    """Um byte por valor, de 0 ao maior do mapa."""
    top = values.max()
    return base64.b64encode(np.round(255 * values / (top if top > 0 else 1)).astype(np.uint8).tobytes()).decode()


def test_files(features, labels, chosen):
    """Índices dos arquivos do teste da seed 42 e, em {classe: posição no teste}, os dois já escolhidos."""
    test = split_dataset(np.arange(len(labels)).reshape(-1, 1), labels, random_state=42).x_test[:, 0]
    position = {}
    for key, data in chosen.items():
        match = np.flatnonzero((features[test] == np.frombuffer(bytes.fromhex(data["bytes"]), dtype=np.uint8)).all(axis=1))
        assert len(match) == 1, f"{key}: {len(match)} arquivos iguais no teste"
        position[key] = int(match[0])
    return test, position


def cnn_reading(features, labels, chosen):
    """A CNN pequena salva, camada a camada. A saída é a média de 8 x 8 posições, e por isso o voto de cada uma é exato."""
    test, position = test_files(features, labels, chosen)
    model = build_model("cnn_pequena", **MODEL_CONFIG)
    model.load_state_dict(torch.load(WEIGHTS_DIR / "42_cnn_pequena.pt", map_location="cpu", weights_only=True))
    model.eval()
    x = torch.tensor(features[test].astype(np.int64))
    with torch.no_grad():
        probability = torch.sigmoid(model(x)).numpy()
        saved = np.load(RESULTS / "testes_externos" / "parciais" / "42_CNN_PEQUENA.npy")[:len(test)]
        assert ((probability >= 0.5) == (saved >= 0.5)).all(), "CNN pequena: decisão diferente da previsão salva"
        out = {"seed": 42, "cores": [[round(255 * float(c)) for c in color] for color in model.colors], "arquivos": {}}
        for key, i in position.items():
            h = model.colors[x[i:i + 1]].permute(0, 2, 1).reshape(1, 3, 32, 32)
            maps = []
            for k, layer in enumerate(model.features):
                h = layer(h)
                if k in (2, 6, 13, 16):  # 1ª convolução, 1ª redução, 2ª redução e última convolução (depois da ReLU)
                    maps.append({"n": h.shape[1], "lado": h.shape[2], "mapas": [encode(m.numpy()) for m in h[0]]})
            votes = torch.einsum("c,chw->hw", model.classifier.weight[0], h[0]) + model.classifier.bias[0]
            final = float(torch.sigmoid(votes.mean()))
            assert abs(final - probability[i]) < 1e-5, f"CNN pequena, {key}: a média dos votos não dá a probabilidade"
            out["arquivos"][key] = {"camadas": maps, "votos": [round(float(v), 3) for v in votes.flatten()],
                                    "probabilidade": round(final, 4)}
    return out


def forest_reading(features, labels, chosen):
    """O Random Forest com campos, treinado de novo: o caminho de perguntas e o voto de cada uma das 500 árvores."""
    test, position = test_files(features, labels, chosen)
    train = split_dataset(np.arange(len(labels)).reshape(-1, 1), labels, random_state=42).x_train[:, 0]
    fields = decode_fields(features)
    x = fields.to_numpy()
    model = RandomForestClassifier(n_estimators=500, random_state=42, n_jobs=-1).fit(x[train], labels[train])
    probability = model.predict_proba(x[test])[:, 1]
    saved = pd.read_csv(RESULTS / "campos_decodificados" / "previsoes.csv", dtype={"round": str})
    saved = saved[(saved.protocol == "principal") & (saved.model == "CAMPOS") & (saved["round"] == "42")].sort_values("sample")
    assert np.abs(saved.probability.to_numpy() - probability).max() < 1e-9, "Random Forest: previsão diferente da salva"

    out = {"seed": 42, "campos": list(fields.columns), "arquivos": {}}
    for key, i in position.items():
        row, trees = x[test[i]].astype(np.float32), []
        for estimator in model.estimators_:
            tree, node, path = estimator.tree_, 0, []
            while tree.children_left[node] >= 0:
                f, threshold = int(tree.feature[node]), float(tree.threshold[node])
                shown = float(f"{threshold:.6g}")
                assert (row[f] <= shown) == (row[f] <= threshold), "o arredondamento mudaria a resposta da pergunta"
                path.append([f, shown])
                node = tree.children_left[node] if row[f] <= threshold else tree.children_right[node]
            value = tree.value[node][0]
            trees.append([round(float(value[1] / value.sum()), 3), path])
        final = float(np.mean([t[0] for t in trees]))
        assert abs(final - probability[i]) < 1e-3, f"Random Forest, {key}: a média das árvores não dá a probabilidade"
        out["arquivos"][key] = {"valores": [float(v) for v in x[test[i]]], "arvores": trees,
                                "probabilidade": round(float(probability[i]), 4)}
    return out


def save_json(name, content):
    (OUTPUT_DIR / name).write_text(json.dumps(content, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    table = pd.concat(from_metrics() + from_predictions(features, labels) + from_site_only(), ignore_index=True)[COLUMNS]
    check(table)
    table["acuracia_balanceada"] = table.acuracia_balanceada.round(6)
    table.to_csv(OUTPUT_DIR / "rodadas.csv", index=False)
    read = readings(features, labels)
    (OUTPUT_DIR / "leituras.json").write_text(json.dumps(read, ensure_ascii=False), encoding="utf-8")
    save_json("leitura_cnn.json", cnn_reading(features, labels, read["arquivos"]))
    save_json("leitura_floresta.json", forest_reading(features, labels, read["arquivos"]))
    summary = table.groupby(["modelo", "entrada", "teste"]).acuracia_balanceada.agg(["mean", "count"]).unstack()
    pd.set_option("display.width", 220)
    print(summary.round(3).to_string())
    print(f"\nSaídas em {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
