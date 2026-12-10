"""IRNN, BiLSTM, BiGRU e Transformer contra as redes do experimento. Ver ../DECISOES.md (seção A7).

Perguntas:
  bidirecional  ler o cabeçalho nos dois sentidos ajuda? (BiLSTM x LSTM, BiGRU x GRU)
  IRNN          dá para melhorar a RNN sem portas, só com ReLU e inicialização na identidade?
  Transformer   a atenção supera a recorrência? (contra a GRU, melhor rede em A5 e A6)

Definido ANTES de rodar:
  configuração  a proposta, igual para todas as redes, sem ajuste de hiperparâmetros
  métricas      acurácia balanceada (limiar 0,5) e AUC
  teste         t pareado corrigido de Nadeau e Bengio (2003), bilateral, alfa = 0,05 (como em A4)
  ajuste        Holm sobre todas as hipóteses (comparações x métricas) de cada protocolo

Protocolos:
  principal     divisão aleatória 70/15/15, seeds 42 a 61, blocos de 16 bytes (64 passos)
  sem_blocos    o mesmo, com 1 byte por passo (1.024 passos): só RNN, IRNN e GRU, para ver se
                a IRNN resolve a perda da RNN em sequências longas
  familia       validação cruzada por família de divisao_por_familia.py (5 partes x 5 repetições)

RNN, LSTM, GRU e Random Forest vêm das saídas já salvas por teste_estatistico.py (A4),
divisao_por_familia.py (A5) e comparacao_modelos.py (A6), com as mesmas divisões e seeds.

Uso (a partir da pasta experimento/, no ambiente torch, depois dos três scripts acima):
    python analises/novas_arquiteturas.py
Treinos já salvos não se repetem.

Acrescentado DEPOIS da primeira rodada: sem blocos, a IRNN divergiu (NaN) e interrompeu o script.
A configuração não mudou; src/train.py passou a parar na divergência e manter a melhor época
anterior, e as divergências são contadas em divergencias.csv.
"""

import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises import divisao_por_familia as family_split  # noqa: E402
from analises.teste_estatistico import ALPHA, SEEDS, corrected_paired_test, holm  # noqa: E402
from src.dataset import load_csv_dataset  # noqa: E402
from src.evaluate import compute_metrics  # noqa: E402

ANALYSES_DIR = EXPERIMENT_DIR / "results" / "analises"
OUTPUT_DIR = ANALYSES_DIR / "novas_arquiteturas"
NEW_MODELS = ["irnn", "bilstm", "bigru", "transformer"]
METRICS = ["balanced_accuracy", "auc"]
# (A, B): diferença = A - B; positiva quando A é melhor.
MAIN_COMPARISONS = [("BILSTM", "LSTM"), ("BIGRU", "GRU"), ("IRNN", "RNN"), ("TRANSFORMER", "GRU")]
COMPARISONS = {
    "principal": MAIN_COMPARISONS,
    "sem_blocos": [("IRNN", "RNN"), ("IRNN", "GRU")],
    "familia": MAIN_COMPARISONS,
}
# Razão teste/treino da correção de Nadeau e Bengio em cada protocolo.
TEST_TRAIN_RATIO = {"principal": 0.15 / 0.70, "sem_blocos": 0.15 / 0.70, "familia": 0.20 / 0.60}


def train_if_missing(name, models, extra_args=()):
    """Treina os modelos nas 20 seeds com main.py, ou lê o resultado já salvo."""
    directory = OUTPUT_DIR / name
    path = directory / "model_metrics.csv"
    if not path.exists():  # main.py só grava as métricas no fim, com todas as seeds
        print(f"Treinando {name}: {', '.join(models)} ({len(SEEDS)} seeds)", flush=True)
        subprocess.run(
            [sys.executable, str(EXPERIMENT_DIR / "main.py"), "--quiet", "--no_baselines",
             "--models", *models, "--output_dir", str(directory), "--seeds", *map(str, SEEDS), *extra_args],
            check=True, cwd=EXPERIMENT_DIR, stdout=subprocess.DEVNULL,
        )
    return pd.read_csv(path)


def count_divergences():
    """Seeds em que o treino divergiu (loss de validação não finita), por protocolo e modelo."""
    rows = []
    for name in ["principal", "sem_blocos"]:
        history = pd.read_csv(OUTPUT_DIR / name / "training_history.csv")
        history["diverged"] = ~np.isfinite(history.val_loss)
        per_seed = history.groupby(["model", "seed"]).diverged.any().reset_index()
        counts = per_seed.groupby("model").diverged.agg(diverged="sum", seeds="count").reset_index()
        rows.append(counts.assign(protocol=name))
    return pd.concat(rows, ignore_index=True)


def load_family_predictions():
    """Treina as redes novas nas mesmas partes de A5 e junta com as previsões de lá."""
    previous = pd.read_csv(ANALYSES_DIR / "divisao_por_familia" / "previsoes.csv")
    features, labels, _ = load_csv_dataset(family_split.DATA_PATH, deduplicate=True)
    families = family_split.load_families(features, labels)
    # Reaproveita o laço de A5 (mesmas partes e seeds), trocando só os modelos e a pasta.
    family_split.NETWORKS = NEW_MODELS
    family_split.BASELINES = []
    family_split.OUTPUT_DIR = OUTPUT_DIR / "familia"
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    new = family_split.run(features, labels, families, device)

    keys = ["protocol", "seed", "fold", "sample"]
    reference = previous[previous.model == "GRU"][keys].sort_values(keys).reset_index(drop=True)
    for _, g in new.groupby("model"):
        assert g[keys].sort_values(keys).reset_index(drop=True).equals(reference), "partes diferentes das de A5"
    return pd.concat([previous, new], ignore_index=True)


def family_rounds(predictions):
    data = predictions[predictions.protocol == "familia"]
    return pd.DataFrame([
        {"round": f"{seed}-{fold}", "model": model, **compute_metrics(g.label, g.probability)}
        for (seed, fold, model), g in data.groupby(["seed", "fold", "model"])
    ])


def compare(protocol, data):
    rows = []
    for metric in METRICS:
        scores = data.pivot(index="round", columns="model", values=metric)
        for a, b in COMPARISONS[protocol]:
            assert not scores[[a, b]].isna().any().any(), f"rodadas sem par em {protocol}"
            result = corrected_paired_test(scores[a] - scores[b], TEST_TRAIN_RATIO[protocol])
            result["rounds_a_better"] = result.pop("seeds_a_better")
            rows.append({"protocol": protocol, "metric": metric, "a": a, "b": b, "rounds": len(scores), **result})
    tests = pd.DataFrame(rows)
    tests["p_holm"] = holm(tests.p_corrected)
    tests["significant"] = tests.p_holm < ALPHA
    return tests


def main():
    saved_main = pd.read_csv(ANALYSES_DIR / "comparacao_modelos" / "principal" / "model_metrics.csv")
    saved_no_chunks = pd.read_csv(ANALYSES_DIR / "teste_estatistico" / "sem_blocos" / "model_metrics.csv")
    protocols = {
        "principal": pd.concat([saved_main, train_if_missing("principal", NEW_MODELS)]),
        "sem_blocos": pd.concat([
            saved_no_chunks, train_if_missing("sem_blocos", ["irnn", "gru"], ["--chunk_size", "1"])]),
    }
    protocols = {p: d.rename(columns={"seed": "round"}) for p, d in protocols.items()}
    predictions = load_family_predictions()
    protocols["familia"] = family_rounds(predictions)

    scores = pd.concat([d.assign(protocol=p) for p, d in protocols.items()])
    summary = scores.groupby(["protocol", "model"])[["balanced_accuracy", "recall", "auc"]].agg(["mean", "std"])
    tests = pd.concat([compare(p, d) for p, d in protocols.items()], ignore_index=True)
    # Mesmo resumo de A5 (por repetição, com o controle aleatório e o recall a 5% de falsos positivos).
    per_repetition = family_split.summarize(predictions)
    family_metrics = ["balanced_accuracy", "recall", "specificity", "auc", "recall_fpr_5"]
    family_summary = per_repetition.groupby(["protocol", "model"])[family_metrics].agg(["mean", "std"])

    scores[["protocol", "round", "model", "balanced_accuracy", "recall", "auc", "parameters", "best_epoch",
            "train_seconds"]].to_csv(OUTPUT_DIR / "metricas_por_rodada.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "resumo.csv")
    family_summary.to_csv(OUTPUT_DIR / "resumo_familia.csv")
    tests.to_csv(OUTPUT_DIR / "testes.csv", index=False)
    divergences = count_divergences()
    divergences.to_csv(OUTPUT_DIR / "divergencias.csv", index=False)

    with pd.option_context("display.width", 250, "display.max_columns", 30, "display.max_rows", 100):
        print(summary.round(3))
        print("\nFamília x aleatório, por repetição (como em A5)")
        print(family_summary.round(3))
        print("\nTreinos que divergiram")
        print(divergences.to_string(index=False))
        print("\nComparações pareadas (A - B)")
        print(tests.round(4).to_string(index=False))
    print(f"\nSaídas em {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
