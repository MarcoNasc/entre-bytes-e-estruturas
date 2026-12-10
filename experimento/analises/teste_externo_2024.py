"""Teste no conjunto novo de 2024: famílias e goodwares que não estão no dataset original.

Pergunta: os modelos treinados no dataset original funcionam nas amostras de teste do Ransomware
Combined Structural Feature Dataset (Moreira e Sales Jr., 2024), com 15 famílias novas?

Nada é ajustado no conjunto novo: treino, validação (early stopping) e configuração são os do
experimento principal. Cada modelo treinado é avaliado em dois conjuntos:
  interno  os 15% de teste da divisão original (controle: deve repetir A6 e A7)
  externo  o conjunto de 2024, sem duplicatas internas e sem cabeçalhos que existem no original

Definido ANTES de rodar:
  modelos      configuração proposta, seeds 42 a 61 (as de A6 e A7)
  métricas     acurácia balanceada (limiar 0,5) e AUC; recall e especificidade para explicar
  comparações  as três de A6: GRU x RNN, Random Forest x RNN, Random Forest x GRU
  incerteza    bootstrap pareado do conjunto externo: sorteia famílias inteiras de ransomware e
               goodwares individuais; a métrica de cada sorteio é a média das 20 seeds

As 20 seeds avaliam as MESMAS amostras externas. O desvio entre seeds mede só a variação do
treino; o intervalo do bootstrap mede a variação de que amostras e famílias caíram no teste.

Cada rede recebe um gerador de lotes novo; em main.py os modelos compartilham o gerador. Por isso só
o primeiro modelo da lista de lá (a RNN) repete exatamente os números de A6.

Uso (a partir de experimento/, ambiente torch, depois de extrair_teste_2024.py):
    python analises/teste_externo_2024.py
Cada seed é salva ao terminar; rodar de novo retoma do que falta.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import roc_auc_score

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.atalho_64bits import fit_predict, is_64_bit  # noqa: E402
from analises.divisao_por_familia import recall_at_fpr  # noqa: E402
from analises.vieses_redes import BATCH_SIZE, DATA_PATH, MODEL_CONFIG, TRAIN_CONFIG  # noqa: E402
from main import set_seed  # noqa: E402
from src.dataset import DatasetSplit, load_csv_dataset, make_dataloaders, split_dataset  # noqa: E402
from src.evaluate import compute_metrics, predict_probabilities  # noqa: E402
from src.models import build_model  # noqa: E402
from src.train import train_model  # noqa: E402

PROCESSED_DIR = EXPERIMENT_DIR / "data" / "processed"
OUTPUT_DIR = EXPERIMENT_DIR / "results" / "analises" / "teste_externo_2024"
SEEDS = list(range(42, 62))
BASELINES = ["LOGREG", "RANDOM_FOREST"]
NETWORKS = ["rnn", "lstm", "gru", "bilstm", "bigru", "irnn", "transformer"]
COMPARISONS = [("GRU", "RNN"), ("RANDOM_FOREST", "RNN"), ("RANDOM_FOREST", "GRU")]
METRICS = ["balanced_accuracy", "recall", "specificity", "auc", "recall_fpr_5"]
N_BOOTSTRAP = 2000


def load_external(original_features):
    """Conjunto novo sem duplicatas e sem cabeçalhos presentes no dataset original."""
    table = pd.read_csv(PROCESSED_DIR / "teste_2024_headers.csv")
    names = pd.read_csv(PROCESSED_DIR / "teste_2024_metadados.csv")["family_name"].fillna("goodware")
    features = table[[str(i) for i in range(1024)]].to_numpy(dtype=np.uint8)
    # Conjunto do Python, e não Series.isin: o isin do pandas não acha bytes que terminam em zero.
    seen = {row.tobytes() for row in original_features}
    keep, copies = [], {"do_original": 0, "internas": 0}
    internal = set()
    for i, row in enumerate(features):
        key = row.tobytes()
        if key in seen:
            copies["do_original"] += 1
        elif key in internal:
            copies["internas"] += 1
        else:
            internal.add(key)
            keep.append(i)
    info = table.loc[keep, ["filename", "GR", "family"]].reset_index(drop=True)
    info["family_name"] = names[keep].to_numpy()
    info["is_64_bit"] = is_64_bit(features[keep])
    print(f"Conjunto novo: {len(features)} linhas, cópias removidas {copies}, ficam {len(keep)} "
          f"({(info.GR == 0).sum()} goodwares, {(info.GR == 1).sum()} ransomwares)", flush=True)
    return features[keep], info["GR"].to_numpy(dtype=np.int64), info


def run_seed(seed, features, labels, x_ext, y_ext, device):
    split = split_dataset(features, labels, random_state=seed)
    n_internal = len(split.y_test)
    # Os dois conjuntos de teste vão juntos na previsão e são separados depois.
    x_eval, y_eval = np.concatenate([split.x_test, x_ext]), np.concatenate([split.y_test, y_ext])
    frames = []

    def add(name, probabilities, best_epoch=None):
        frames.append(pd.DataFrame({
            "seed": seed, "model": name,
            "set": np.where(np.arange(len(y_eval)) < n_internal, "interno", "externo"),
            "sample": np.r_[np.arange(n_internal), np.arange(len(y_ext))],
            "label": y_eval, "probability": probabilities, "best_epoch": best_epoch,
        }))

    for name in BASELINES:
        add(name, fit_predict(name, seed, split.x_train, split.y_train, x_eval))
    for name in NETWORKS:
        loaders = make_dataloaders(
            DatasetSplit(split.x_train, split.y_train, split.x_val, split.y_val, x_eval, y_eval),
            BATCH_SIZE, MODEL_CONFIG["representation"], 1024, seed)
        set_seed(seed)
        model = build_model(name, **MODEL_CONFIG)
        _, best_epoch = train_model(model, loaders[0], loaders[1], device=device, verbose=False, **TRAIN_CONFIG)
        add(name.upper(), predict_probabilities(model, loaders[2], device)[1], best_epoch)
    return pd.concat(frames, ignore_index=True)


def metrics_of(g):
    m = compute_metrics(g.label, g.probability)
    return {"balanced_accuracy": m["balanced_accuracy"], "recall": m["recall"],
            "specificity": m["true_negative"] / (m["true_negative"] + m["false_positive"]),
            "auc": m["auc"], "recall_fpr_5": recall_at_fpr(g.label, g.probability, 0.05)}


def bootstrap(external, info):
    """Intervalos de 95% no conjunto externo, por modelo e para as diferenças pareadas."""
    models = sorted(external.model.unique())
    # (modelo, seed, amostra)
    cube = np.stack([external[external.model == m].pivot(index="seed", columns="sample", values="probability")
                     .to_numpy() for m in models])
    goodware = np.flatnonzero(info.GR == 0)
    families = [np.flatnonzero(info.family == f) for f in sorted(info.family[info.GR == 1].unique())]
    rng = np.random.default_rng(0)
    draws = {"balanced_accuracy": [], "auc": []}
    for _ in range(N_BOOTSTRAP):
        g = rng.choice(goodware, len(goodware))
        r = np.concatenate([families[k] for k in rng.integers(0, len(families), len(families))])
        p_g, p_r = cube[:, :, g], cube[:, :, r]
        draws["balanced_accuracy"].append((((p_r >= 0.5).mean(2) + (p_g < 0.5).mean(2)) / 2).mean(1))
        y = np.r_[np.zeros(len(g)), np.ones(len(r))]
        scores = np.concatenate([p_g, p_r], axis=2)
        draws["auc"].append([np.mean([roc_auc_score(y, s) for s in model]) for model in scores])
    rows = []
    for metric, values in draws.items():
        values = pd.DataFrame(values, columns=models)
        series = {m: values[m] for m in models} | {f"{a} - {b}": values[a] - values[b] for a, b in COMPARISONS}
        for name, s in series.items():
            low, high = np.percentile(s, [2.5, 97.5])
            rows.append({"metric": metric, "item": name, "ci_low": low, "ci_high": high})
    return pd.DataFrame(rows)


def main():
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    x_ext, y_ext, info = load_external(features)
    partial_dir = OUTPUT_DIR / "parciais"
    partial_dir.mkdir(parents=True, exist_ok=True)
    info.to_csv(OUTPUT_DIR / "amostras_externas.csv", index_label="sample")

    parts = []
    for seed in SEEDS:
        path = partial_dir / f"{seed}.csv"
        if not path.exists():
            temporary = path.with_suffix(".tmp")
            run_seed(seed, features, labels, x_ext, y_ext, device).to_csv(temporary, index=False)
            temporary.replace(path)
            print(f"seed {seed} concluída", flush=True)
        parts.append(pd.read_csv(path))
    predictions = pd.concat(parts, ignore_index=True)

    per_seed = pd.DataFrame([{"set": s, "model": m, "seed": k, **metrics_of(g)}
                             for (s, m, k), g in predictions.groupby(["set", "model", "seed"])])
    summary = per_seed.groupby(["model", "set"])[METRICS].agg(["mean", "std"])

    external = predictions[predictions.set == "externo"].merge(
        info.reset_index(names="sample")[["sample", "family_name", "is_64_bit"]], on="sample")
    external["detected"] = external.probability >= 0.5
    ransomware, goodware = external[external.label == 1], external[external.label == 0]
    per_family = ransomware.pivot_table(index="family_name", columns="model", values="detected")
    per_family.insert(0, "amostras", info[info.GR == 1].family_name.value_counts())
    per_arch = pd.concat({
        "recall": ransomware.pivot_table(index="is_64_bit", columns="model", values="detected"),
        "especificidade": 1 - goodware.pivot_table(index="is_64_bit", columns="model", values="detected"),
    })
    intervals = bootstrap(external, info)

    predictions.to_csv(OUTPUT_DIR / "previsoes.csv", index=False)
    per_seed.to_csv(OUTPUT_DIR / "metricas_por_seed.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "resumo.csv")
    per_family.to_csv(OUTPUT_DIR / "recall_por_familia.csv")
    per_arch.to_csv(OUTPUT_DIR / "por_arquitetura.csv")
    intervals.to_csv(OUTPUT_DIR / "intervalos_bootstrap.csv", index=False)

    with pd.option_context("display.width", 250, "display.max_columns", 30, "display.max_rows", 200):
        print(summary.round(3), "\n\nRecall por família nova:\n", per_family.round(2))
        print("\nPor arquitetura (True = 64 bits):\n", per_arch.round(3))
        print("\nIntervalos de 95% no conjunto externo:\n", intervals.round(3).to_string(index=False))
    print(f"\nSaídas em {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
