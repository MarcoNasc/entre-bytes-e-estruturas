"""Quanto os modelos detectam quando quase não podem errar com programas legítimos?
Ver ../DECISOES.md (seção A19).

Um antivírus precisa de poucos falsos positivos. Em vez do limiar 0,5, aqui o limiar de cada modelo
é escolhido na VALIDAÇÃO para acusar no máximo 1% ou 5% dos goodwares, e depois aplicado no teste.
Também se mede a calibração: quando o modelo diz 90%, ele acerta em 90% das vezes?

Definido ANTES de rodar:
  modelos     RANDOM_FOREST, CAMPOS, RNN e GRU (modelos_robustez.py), seeds 42 a 61
  conjuntos   teste interno e conjunto de 2024; o limiar vem sempre da validação interna
  limiares    0,5; 1% e 5% de falsos positivos na validação
  métricas    recall e taxa de falsos positivos realmente obtida
  calibração  erro de calibração esperado (ECE, 10 faixas) e escore de Brier, antes e depois de
              recalibrar com Platt (regressão logística sobre o logit, ajustada na validação)

Menos de 1% não é medido: o teste interno tem cerca de 169 goodwares, e 1% já são 1 ou 2 arquivos.
É uma análise descritiva, sem teste estatístico.

Uso (a partir de experimento/, ambiente torch):
    python analises/falsos_positivos.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises import teste_externo_2024 as external_test  # noqa: E402
from analises.modelos_robustez import MODELS, device_available, fit_models, save_partial  # noqa: E402
from analises.vieses_redes import DATA_PATH  # noqa: E402
from src.dataset import load_csv_dataset, split_dataset  # noqa: E402

OUTPUT_DIR = EXPERIMENT_DIR / "results" / "analises" / "falsos_positivos"
SEEDS = list(range(42, 62))
TARGETS = [0.01, 0.05]
N_BINS = 10


def run_seed(seed, features, labels, x_ext, y_ext, device):
    split = split_dataset(features, labels, random_state=seed)
    predictors = fit_models(seed, split.x_train, split.y_train, split.x_val, split.y_val, device)
    sets = {"validacao": (split.x_val, split.y_val), "interno": (split.x_test, split.y_test),
            "externo": (x_ext, y_ext)}
    return pd.concat([
        pd.DataFrame({"seed": seed, "model": m, "set": name, "sample": np.arange(len(y)),
                      "label": y, "probability": predictors[m](x)})
        for name, (x, y) in sets.items() for m in MODELS
    ], ignore_index=True)


def threshold_for(labels, probabilities, max_fpr):
    """Menor limiar com que no máximo max_fpr dos goodwares são acusados (acusar = p >= limiar)."""
    goodware = np.sort(probabilities[labels == 0])[::-1]
    allowed = int(np.floor(max_fpr * len(goodware)))
    return np.nextafter(goodware[allowed], np.inf)


def logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p)).reshape(-1, 1)


def expected_calibration_error(labels, probabilities):
    """Média, ponderada pelo tamanho da faixa, de |fração de ransomware - probabilidade média|."""
    bins = np.minimum((probabilities * N_BINS).astype(int), N_BINS - 1)
    return sum(abs(labels[bins == b].mean() - probabilities[bins == b].mean()) * (bins == b).mean()
               for b in np.unique(bins))


def evaluate(predictions):
    thresholds, calibration = [], []
    for (seed, model), g in predictions.groupby(["seed", "model"]):
        val = g[g.set == "validacao"]
        y_val, p_val = val.label.to_numpy(), val.probability.to_numpy()
        platt = LogisticRegression(C=1e6, max_iter=1000).fit(logit(p_val), y_val)
        rules = {"0,5": 0.5} | {f"FP {int(t * 100)}%": threshold_for(y_val, p_val, t) for t in TARGETS}
        for set_name in ("interno", "externo"):
            test = g[g.set == set_name]
            y, p = test.label.to_numpy(), test.probability.to_numpy()
            for rule, threshold in rules.items():
                flagged = p >= threshold
                thresholds.append({"seed": seed, "model": model, "set": set_name, "rule": rule,
                                   "threshold": threshold, "recall": flagged[y == 1].mean(),
                                   "fpr": flagged[y == 0].mean()})
            for version, q in (("original", p), ("platt", platt.predict_proba(logit(p))[:, 1])):
                calibration.append({"seed": seed, "model": model, "set": set_name, "version": version,
                                    "ece": expected_calibration_error(y, q), "brier": np.mean((q - y) ** 2)})
    return pd.DataFrame(thresholds), pd.DataFrame(calibration)


def main():
    device = device_available()
    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    x_ext, y_ext, _ = external_test.load_external(features)
    partial_dir = OUTPUT_DIR / "parciais"
    partial_dir.mkdir(parents=True, exist_ok=True)

    parts = []
    for seed in SEEDS:
        path = partial_dir / f"{seed}.csv"
        if not path.exists():
            save_partial(run_seed(seed, features, labels, x_ext, y_ext, device), path)
            print(f"seed {seed} concluída", flush=True)
        parts.append(pd.read_csv(path))
    predictions = pd.concat(parts, ignore_index=True)
    thresholds, calibration = evaluate(predictions)

    t_summary = thresholds.groupby(["set", "rule", "model"])[["recall", "fpr"]].agg(["mean", "std"])
    c_summary = calibration.groupby(["set", "model", "version"])[["ece", "brier"]].agg(["mean", "std"])
    thresholds.to_csv(OUTPUT_DIR / "limiares_por_seed.csv", index=False)
    calibration.to_csv(OUTPUT_DIR / "calibracao_por_seed.csv", index=False)
    t_summary.to_csv(OUTPUT_DIR / "resumo_limiares.csv")
    c_summary.to_csv(OUTPUT_DIR / "resumo_calibracao.csv")

    with pd.option_context("display.width", 200, "display.max_rows", 200):
        print(thresholds.groupby(["set", "rule", "model"])[["recall", "fpr"]].mean().round(3))
        print(calibration.groupby(["set", "model", "version"])[["ece", "brier"]].mean().round(3))
    print(f"\nSaídas em {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
