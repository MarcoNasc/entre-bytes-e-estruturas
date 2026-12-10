"""Treinar sem os campos editáveis protege contra a adulteração de A18? Ver ../DECISOES.md (A23).

A defesa zera, em TODA entrada (treino, validação e teste), os mesmos grupos de bytes que o ataque
de A18 altera. Como o ataque só mexe nesses bytes, depois de zerá-los o arquivo adulterado e o
original ficam idênticos: a defesa anula esse ataque por construção. O que precisa ser medido é o
preço: quanto o modelo perde sem essa informação.

Definido ANTES de rodar:
  modelos    RANDOM_FOREST, CAMPOS, RNN e GRU (modelos_robustez.py), seeds 42 a 61
  condições  com_campos (referência) e sem_campos (defesa), com as mesmas divisões
  conjuntos  teste interno e conjunto de 2024
  métricas   acurácia balanceada (limiar 0,5), recall, especificidade e AUC; recall com no máximo
             1% de falsos positivos, limiar escolhido na validação (A19)
  teste      t pareado corrigido de Nadeau e Bengio no teste interno, sem_campos - com_campos,
             com Holm sobre 8 hipóteses (4 modelos x acurácia balanceada e AUC)

As duas condições são treinadas na CPU, para não disputar a GPU; os números de com_campos podem
diferir um pouco dos de A18 e A19.

Uso (a partir de experimento/, ambiente torch):
    python analises/defesa_adulteracao.py
"""

import ctypes
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises import teste_externo_2024 as external_test  # noqa: E402
from analises.adulteracao_cabecalho import GROUPS, tamper  # noqa: E402
from analises.falsos_positivos import threshold_for  # noqa: E402
from analises.modelos_robustez import MODELS, fit_models, save_partial, specificity  # noqa: E402
from analises.teste_estatistico import ALPHA, corrected_paired_test, holm  # noqa: E402
from analises.vieses_redes import DATA_PATH  # noqa: E402
from src.dataset import load_csv_dataset, split_dataset  # noqa: E402
from src.evaluate import compute_metrics  # noqa: E402

OUTPUT_DIR = EXPERIMENT_DIR / "results" / "analises" / "defesa_adulteracao"
SEEDS = list(range(42, 62))
THREADS = 4
METRICS = ["balanced_accuracy", "recall", "specificity", "auc", "recall_fp_1"]


def remove_fields(features):
    return np.stack([tamper(row, GROUPS) for row in features])


def check_defense(features, labels):
    """Confere a premissa: com os campos zerados, adulterar não muda a entrada do modelo."""
    donors = features[labels == 0]
    rng = np.random.default_rng(0)
    targets = features[labels == 1]
    attacked = np.stack([tamper(row, GROUPS, donors[rng.integers(len(donors))]) for row in targets])
    assert (attacked != targets).any(), "o ataque não alterou nada"
    assert np.array_equal(remove_fields(attacked), remove_fields(targets)), "o ataque atravessa a defesa"


def run_seed(seed, versions, labels, y_ext, device):
    """versions: condição -> (bytes do dataset original, bytes do conjunto de 2024)."""
    frames = []
    for condition, (features, x_ext) in versions.items():
        split = split_dataset(features, labels, random_state=seed)
        predictors = fit_models(seed, split.x_train, split.y_train, split.x_val, split.y_val, device)
        sets = {"validacao": (split.x_val, split.y_val), "interno": (split.x_test, split.y_test),
                "externo": (x_ext, y_ext)}
        for name, (x, y) in sets.items():
            for m in MODELS:
                frames.append(pd.DataFrame({"seed": seed, "condition": condition, "model": m, "set": name,
                                            "sample": np.arange(len(y)), "label": y,
                                            "probability": predictors[m](x)}))
    return pd.concat(frames, ignore_index=True)


def evaluate(predictions):
    rows = []
    for (seed, condition, model), g in predictions.groupby(["seed", "condition", "model"]):
        val = g[g.set == "validacao"]
        threshold = threshold_for(val.label.to_numpy(), val.probability.to_numpy(), 0.01)
        for set_name in ("interno", "externo"):
            test = g[g.set == set_name]
            m = compute_metrics(test.label, test.probability)
            flagged = test.probability >= threshold
            rows.append({"seed": seed, "condition": condition, "model": model, "set": set_name,
                         "balanced_accuracy": m["balanced_accuracy"], "recall": m["recall"],
                         "specificity": specificity(test.label, test.probability >= 0.5), "auc": m["auc"],
                         "recall_fp_1": flagged[test.label == 1].mean(), "fpr_at_1": flagged[test.label == 0].mean()})
    return pd.DataFrame(rows)


def main():
    # Prioridade abaixo do normal no Windows: cede a CPU a quem mais estiver rodando.
    if sys.platform == "win32":
        kernel = ctypes.windll.kernel32
        kernel.GetCurrentProcess.restype = ctypes.c_void_p
        kernel.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        kernel.SetPriorityClass(kernel.GetCurrentProcess(), 0x4000)
    torch.set_num_threads(THREADS)
    device = torch.device("cpu")

    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    x_ext, y_ext, _ = external_test.load_external(features)
    check_defense(features, labels)
    # A deduplicação e a divisão são as mesmas nas duas condições.
    versions = {"com_campos": (features, x_ext),
                "sem_campos": (remove_fields(features), remove_fields(x_ext))}
    partial_dir = OUTPUT_DIR / "parciais"
    partial_dir.mkdir(parents=True, exist_ok=True)

    parts = []
    for seed in SEEDS:
        path = partial_dir / f"{seed}.csv"
        if not path.exists():
            save_partial(run_seed(seed, versions, labels, y_ext, device), path)
            print(f"seed {seed} concluída", flush=True)
        parts.append(pd.read_csv(path))
    scores = evaluate(pd.concat(parts, ignore_index=True))
    summary = scores.groupby(["set", "model", "condition"])[METRICS + ["fpr_at_1"]].agg(["mean", "std"])

    rows = []
    for metric in ("balanced_accuracy", "auc"):
        table = scores[scores.set == "interno"].pivot(index="seed", columns=["model", "condition"], values=metric)
        for m in MODELS:
            difference = table[(m, "sem_campos")] - table[(m, "com_campos")]
            rows.append({"metric": metric, "model": m, **corrected_paired_test(difference, 0.15 / 0.70)})
    tests = pd.DataFrame(rows)
    tests["p_holm"] = holm(tests.p_corrected)
    tests["significant"] = tests.p_holm < ALPHA

    scores.to_csv(OUTPUT_DIR / "metricas_por_seed.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "resumo.csv")
    tests.to_csv(OUTPUT_DIR / "testes.csv", index=False)
    with pd.option_context("display.width", 200, "display.max_rows", 100):
        print(scores.groupby(["set", "model", "condition"])[METRICS + ["fpr_at_1"]].mean().round(3).to_string())
        print(tests[["metric", "model", "mean_difference", "ci_low", "ci_high", "p_holm"]].round(4)
              .to_string(index=False))
    print(f"\nSaídas em {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
