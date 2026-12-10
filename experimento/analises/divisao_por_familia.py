"""Divisão por família de ransomware (P1). Ver ../DECISOES.md (seção A5).

Pergunta: os modelos reconhecem famílias de ransomware que nunca viram no treino?

Na divisão aleatória, variantes quase idênticas da mesma família caem no treino e no teste.
Aqui comparamos dois protocolos de validação cruzada com 5 partes:
  familia    cada família fica inteira em uma parte: teste e validação só têm famílias
             ausentes do treino
  aleatoria  controle: os MESMOS goodwares em cada parte e o MESMO número de ransomwares,
             mas com os ransomwares sorteados sem olhar a família

Em cada rodada, 3 partes são treino, 1 é validação (early stopping das redes) e 1 é teste.
Os baselines treinam só nas 3 partes de treino, como as redes. Cada amostra é testada
exatamente uma vez por repetição; são 5 repetições com sorteios diferentes.

Uso (a partir da pasta experimento/, no ambiente torch):
    python analises/divisao_por_familia.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import roc_auc_score, roc_curve

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.atalho_64bits import fit_predict  # noqa: E402
from analises.vieses_redes import BATCH_SIZE, DATA_PATH, MODEL_CONFIG, TRAIN_CONFIG  # noqa: E402
from main import set_seed  # noqa: E402
from src.dataset import DatasetSplit, load_csv_dataset, make_dataloaders  # noqa: E402
from src.evaluate import compute_metrics, predict_probabilities  # noqa: E402
from src.models import build_model  # noqa: E402
from src.train import train_model  # noqa: E402

OUTPUT_DIR = EXPERIMENT_DIR / "results" / "analises" / "divisao_por_familia"
SEEDS = [42, 43, 44, 45, 46]
N_FOLDS = 5
BASELINES = ["LOGREG", "RANDOM_FOREST"]
NETWORKS = ["rnn", "lstm", "gru"]


def load_families(features, labels):
    """Família de cada amostra deduplicada (0 = goodware), na mesma ordem de load_csv_dataset."""
    dataframe = pd.read_csv(DATA_PATH)
    raw = dataframe[[str(i) for i in range(1024)]].to_numpy(dtype=np.uint8)
    keep = ~pd.Series([r.tobytes() for r in raw]).duplicated(keep="first").to_numpy()
    if not (np.array_equal(raw[keep], features) and np.array_equal(dataframe["GR"].to_numpy()[keep], labels)):
        raise ValueError("A ordem das amostras não coincide com a de load_csv_dataset.")
    return dataframe["family"].to_numpy()[keep]


def assign_folds(labels, families, seed):
    """Devolve a parte (0 a 4) de cada amostra nos dois protocolos."""
    rng = np.random.default_rng(seed)
    by_family = np.empty(len(labels), dtype=int)

    goodware = rng.permutation(np.flatnonzero(labels == 0))
    by_family[goodware] = np.arange(len(goodware)) % N_FOLDS

    # Famílias em ordem sorteada; cada uma vai para a parte com menos ransomwares até agora.
    sizes = np.zeros(N_FOLDS, dtype=int)
    for family in rng.permutation(np.unique(families[labels == 1])):
        members = families == family
        fold = sizes.argmin()
        by_family[members] = fold
        sizes[fold] += members.sum()

    # Controle: embaralha só os ransomwares entre as partes, mantendo os tamanhos.
    at_random = by_family.copy()
    ransomware = np.flatnonzero(labels == 1)
    at_random[ransomware] = rng.permutation(by_family[ransomware])
    return {"familia": by_family, "aleatoria": at_random}


def run(features, labels, families, device):
    """Cada repetição é independente e salva ao terminar: se a execução cair, rodar de novo
    retoma da primeira que falta. Para recomeçar do zero, apague a pasta parciais/."""
    partial_dir = OUTPUT_DIR / "parciais"
    partial_dir.mkdir(parents=True, exist_ok=True)
    all_predictions = []
    for seed in SEEDS:
        for protocol, folds in assign_folds(labels, families, seed).items():
            partial_path = partial_dir / f"{seed}_{protocol}.csv"
            if partial_path.exists():
                all_predictions.append(pd.read_csv(partial_path))
                print(f"repetição {seed} | {protocol} já estava pronta", flush=True)
                continue
            predictions = []
            for k in range(N_FOLDS):
                te = np.flatnonzero(folds == k)
                va = np.flatnonzero(folds == (k + 1) % N_FOLDS)
                tr = np.flatnonzero((folds != k) & (folds != (k + 1) % N_FOLDS))
                if protocol == "familia":
                    seen = set(families[np.concatenate([tr, va])]) - {0}
                    assert not seen & (set(families[te]) - {0}), "família do teste no treino/validação"
                    assert not (set(families[tr]) & set(families[va])) - {0}, "família da validação no treino"

                probabilities = {
                    name: fit_predict(name, seed, features[tr], labels[tr], features[te]) for name in BASELINES
                }
                loaders = make_dataloaders(
                    DatasetSplit(features[tr], labels[tr], features[va], labels[va], features[te], labels[te]),
                    BATCH_SIZE, MODEL_CONFIG["representation"], 1024, seed,
                )
                for name in NETWORKS:
                    set_seed(seed)
                    model = build_model(name, **MODEL_CONFIG)
                    train_model(model, loaders[0], loaders[1], device=device, verbose=False, **TRAIN_CONFIG)
                    probabilities[name.upper()] = predict_probabilities(model, loaders[2], device)[1]

                for name, p in probabilities.items():
                    predictions.append(pd.DataFrame({
                        "protocol": protocol, "seed": seed, "fold": k, "model": name, "sample": te,
                        "label": labels[te], "family": families[te], "probability": p,
                    }))
            finished = pd.concat(predictions, ignore_index=True)
            temporary = partial_path.with_suffix(".tmp")
            finished.to_csv(temporary, index=False)
            temporary.replace(partial_path)  # só vira .csv quando está completo
            all_predictions.append(finished)
            print(f"repetição {seed} | {protocol} concluída", flush=True)
    return pd.concat(all_predictions, ignore_index=True)


def recall_at_fpr(labels, probabilities, max_fpr):
    fpr, tpr, _ = roc_curve(labels, probabilities, drop_intermediate=False)
    return tpr[fpr <= max_fpr].max()


def summarize(predictions):
    """Métricas por repetição: cada amostra conta uma vez. A AUC é a média das 5 partes,
    porque notas de modelos diferentes não são comparáveis entre si."""
    rows = []
    for (protocol, model, seed), g in predictions.groupby(["protocol", "model", "seed"]):
        m = compute_metrics(g.label, g.probability)
        auc = np.mean([roc_auc_score(f.label, f.probability) for _, f in g.groupby("fold")])
        # Recall com a mesma taxa de falsos positivos (5%) para todos os modelos. O limiar sai
        # do próprio teste: serve para comparar modelos, não para estimar desempenho em uso.
        tpr_at_5 = np.mean([recall_at_fpr(f.label, f.probability, 0.05) for _, f in g.groupby("fold")])
        rows.append({"protocol": protocol, "model": model, "seed": seed,
                     "balanced_accuracy": m["balanced_accuracy"], "recall": m["recall"],
                     "specificity": m["true_negative"] / (m["true_negative"] + m["false_positive"]), "auc": auc,
                     "recall_fpr_5": tpr_at_5})
    return pd.DataFrame(rows)


def main():
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    features, labels, report = load_csv_dataset(DATA_PATH, deduplicate=True)
    families = load_families(features, labels)
    print(f"Amostras: {report['samples']} | famílias: {len(np.unique(families)) - 1} | dispositivo: {device}", flush=True)

    predictions = run(features, labels, families, device)
    per_seed = summarize(predictions)
    metrics = ["balanced_accuracy", "recall", "specificity", "auc", "recall_fpr_5"]
    summary = per_seed.groupby(["model", "protocol"])[metrics].agg(["mean", "std"]).round(3)
    wide = per_seed.pivot(index=["model", "seed"], columns="protocol", values=metrics)
    drop = pd.DataFrame({m: wide[m]["familia"] - wide[m]["aleatoria"] for m in metrics})
    drop_summary = drop.groupby("model").agg(["mean", "std"]).round(3)

    # Recall por família: fração das amostras da família detectadas, média das 5 repetições.
    ransomware = predictions[predictions.label == 1].assign(detected=lambda d: d.probability >= 0.5)
    per_family = ransomware.pivot_table(index="family", columns=["protocol", "model"], values="detected").round(2)
    per_family.insert(0, "amostras", pd.Series(families[labels == 1]).value_counts())

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    predictions.to_csv(OUTPUT_DIR / "previsoes.csv", index=False)
    per_seed.to_csv(OUTPUT_DIR / "metricas_por_repeticao.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "resumo.csv")
    drop_summary.to_csv(OUTPUT_DIR / "diferenca_pareada.csv")
    per_family.to_csv(OUTPUT_DIR / "recall_por_familia.csv")

    with pd.option_context("display.width", 250, "display.max_columns", 30, "display.max_rows", 100):
        print(summary, "\n\nDiferença pareada (família - aleatória):\n", drop_summary)
        print("\nRecall por família:\n", per_family)
    print(f"\nSaídas em {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
