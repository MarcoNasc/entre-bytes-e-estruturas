"""O que os números significam quando ransomware é raro? (A36). Ver ../DECISOES.md (A36).

A acurácia balanceada trata as duas classes como igualmente frequentes. Num ambiente real, a maior parte
dos executáveis é legítima, e uma taxa pequena de falsos positivos pode produzir mais alarmes falsos que
detecções. Esta análise só reaproveita previsões já salvas: nenhum modelo é treinado.

Definido ANTES de rodar:
  modelos      RNN, GRU, RANDOM_FOREST, CAMPOS, CAMPOS_SEM_ORIGEM, XCEPTION (testes_externos.py, A21) e
               XGBOOST, HIST_GB (boosting_robustez.py, A34). Ficam de fora os vizinhos (saída 0/1, sem limiar)
               e o conjunto de 2024 e o teste interno, com 124 e cerca de 169 programas legítimos: poucos
               para medir taxas de 0,1%.
  seeds        42 a 61, treinadas só no dataset original
  prevalência  1% e 0,1% de ransomware entre os executáveis
  parte 1      limiar 0,5 em cada conjunto (RanDS; MarauderMap + Goodware): recall e taxa de falsos positivos
               (TFP) por seed, e, para cada prevalência p, a precisão  recall·p / (recall·p + TFP·(1 − p))  e o
               número de alarmes falsos por ransomware detectado  TFP·(1 − p) / (recall·p).
  parte 2      limiar para TFP de 0,1%, escolhido nos programas legítimos de uma base e aplicado a outra:
               mesma_fonte    metade dos legítimos do RanDS (sorteio fixo por seed) escolhe o limiar; mede-se
                              na outra metade e nos ransomwares do RanDS
               outra_fonte    todos os legítimos do RanDS escolhem o limiar; mede-se no MarauderMap + Goodware
               Regra: acusa quando a nota passa do limiar t, com t o menor valor que deixa no máximo 0,1%
               dos legítimos de calibração acima dele.
  É uma análise descritiva: média e amplitude entre as seeds, sem teste estatístico.

Uso (a partir de experimento/; só CPU, segundos):
    python analises/prevalencia.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.testes_externos import load_external, test_sets  # noqa: E402
from analises.vieses_redes import DATA_PATH  # noqa: E402
from src.dataset import load_csv_dataset, split_dataset  # noqa: E402

RESULTS = EXPERIMENT_DIR / "results" / "analises"
OUTPUT_DIR = RESULTS / "prevalencia"
SEEDS = list(range(42, 62))
FROM_A21 = ["RNN", "GRU", "RANDOM_FOREST", "CAMPOS", "CAMPOS_SEM_ORIGEM", "XCEPTION"]
FROM_A34 = ["XGBOOST", "HIST_GB"]
PREVALENCES = [0.01, 0.001]
TARGET_FPR = 0.001


def external_predictions(labels, n_ext, n_2024):
    """{modelo: matriz (seeds, amostras externas)}, na ordem de externos_metadados.csv."""
    out = {m: [] for m in FROM_A21 + FROM_A34}
    for seed in SEEDS:
        n_test = len(split_dataset(np.arange(len(labels)).reshape(-1, 1), labels, random_state=seed).y_test)
        for m in FROM_A21:
            p = np.load(RESULTS / "testes_externos" / "parciais" / f"{seed}_{m}.npy")
            out[m].append(p[n_test:])
        saved = np.load(RESULTS / "boosting_robustez" / "parciais" / f"previsoes_{seed}.npz")
        for m in FROM_A34:
            out[m].append(saved[m][n_test + n_2024:])
    out = {m: np.stack(v) for m, v in out.items()}
    assert all(v.shape == (len(SEEDS), n_ext) for v in out.values())
    return out


def threshold_for(negatives, fpr=TARGET_FPR):
    """Menor t com no máximo fpr dos negativos estritamente acima de t."""
    return np.quantile(negatives, 1 - fpr, method="higher")


def at_prevalence(recall, fpr, p):
    precision = recall * p / (recall * p + fpr * (1 - p)) if recall > 0 else 0.0
    false_per_true = fpr * (1 - p) / (recall * p) if recall > 0 else np.inf
    return precision, false_per_true


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    _, info = load_external()
    n_2024 = len(pd.read_csv(RESULTS / "teste_externo_2024" / "amostras_externas.csv"))
    sets = test_sets(info)
    preds = external_predictions(labels, len(info), n_2024)

    rows = []
    for model, matrix in preds.items():
        for k, seed in enumerate(SEEDS):
            # parte 1: limiar 0,5
            for name, (pos, neg) in sets.items():
                recall, fpr = (matrix[k, pos] >= 0.5).mean(), (matrix[k, neg] >= 0.5).mean()
                row = {"parte": "limiar_0.5", "conjunto": name, "model": model, "seed": seed,
                       "recall": recall, "fpr": fpr}
                for p in PREVALENCES:
                    row[f"precisao_{p}"], row[f"falsos_por_deteccao_{p}"] = at_prevalence(recall, fpr, p)
                rows.append(row)
            # parte 2: limiar para 0,1% de falsos positivos
            pos_r, neg_r = sets["rands"]
            half = np.random.default_rng(seed).permutation(neg_r)
            calibration, held_out = half[:len(half) // 2], half[len(half) // 2:]
            t = threshold_for(matrix[k, calibration])
            scenarios = {"mesma_fonte": (pos_r, held_out, t),
                         "outra_fonte": (*sets["outras_fontes"], threshold_for(matrix[k, neg_r]))}
            for name, (pos, neg, t) in scenarios.items():
                recall, fpr = (matrix[k, pos] > t).mean(), (matrix[k, neg] > t).mean()
                row = {"parte": "tfp_0.1%", "conjunto": name, "model": model, "seed": seed,
                       "limiar": t, "recall": recall, "fpr": fpr}
                for p in PREVALENCES:
                    row[f"precisao_{p}"], row[f"falsos_por_deteccao_{p}"] = at_prevalence(recall, fpr, p)
                rows.append(row)
    table = pd.DataFrame(rows)
    table.to_csv(OUTPUT_DIR / "por_seed.csv", index=False)

    # Precisão e alarmes falsos a partir do recall e da TFP médios entre seeds: a média das razões explode
    # quando uma seed tem recall perto de zero.
    summary = table.groupby(["parte", "conjunto", "model"])[["recall", "fpr"]].mean()
    for p in PREVALENCES:
        pairs = [at_prevalence(r, f, p) for r, f in zip(summary.recall, summary.fpr)]
        summary[f"precisao_{p}"] = [a for a, _ in pairs]
        summary[f"falsos_por_deteccao_{p}"] = [b for _, b in pairs]
    summary.to_csv(OUTPUT_DIR / "resumo.csv")
    ranges = table.groupby(["parte", "conjunto", "model"])[["recall", "fpr"]].agg(["min", "max"])
    ranges.to_csv(OUTPUT_DIR / "amplitude.csv")
    with pd.option_context("display.width", 220, "display.max_rows", 200):
        print(summary.round(4))
        print("\nAmplitude entre seeds:\n", ranges.round(4))
    print(f"\nSaídas em {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
