"""Dá para reduzir o alarme falso fora do dataset só mudando o limiar, sem treinar de novo? (A28)

Usa as previsões salvas por testes_externos.py (A21); não treina nada.

Definido ANTES de rodar:
  cenário   quem vai usar o modelo tem uma amostra dos programas legítimos do próprio ambiente, mas
            não tem ransomwares rotulados
  método    o limiar é o menor que acusa no máximo ALVO dos programas legítimos da amostra; é medido
            no restante dos programas legítimos e em todos os ransomwares do mesmo conjunto
  amostras  50, 100 e 500 programas legítimos; 20 sorteios por seed
  alvos     5% e 10% de falsos positivos
  conjuntos rands e outras_fontes (os de A21)
  modelos   os 19 de A21
  métricas  falsos positivos, ransomware detectado e acurácia balanceada, ao lado do limiar 0,5

Uso (a partir de experimento/, ambiente torch, depois de testes_externos.py):
    python analises/limiar_externo.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.testes_externos import SEEDS, load_external, load_predictions, test_sets  # noqa: E402
from analises.vieses_redes import DATA_PATH  # noqa: E402
from src.dataset import load_csv_dataset  # noqa: E402

OUTPUT_DIR = EXPERIMENT_DIR / "results" / "analises" / "limiar_externo"
SIZES = [50, 100, 500]
TARGETS = [0.05, 0.10]
DRAWS = 20


def threshold_for(scores, target):
    """Menor limiar com no máximo `target` das notas ACIMA dele (acusar é nota > limiar)."""
    ordered = np.sort(scores)[::-1]
    return ordered[int(np.floor(target * len(ordered)))]


def main():
    _, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    _, info = load_external()
    external, _ = load_predictions(SEEDS, labels, info)
    rows = []
    for set_name, (positive, negative) in test_sets(info).items():
        for model, matrix in external.items():
            rng = np.random.default_rng(0)  # os mesmos sorteios para todos os modelos
            for k, seed in enumerate(SEEDS):
                ransom, legit = matrix[k, positive], matrix[k, negative]
                recall, fpr = (ransom >= 0.5).mean(), (legit >= 0.5).mean()
                rows.append({"set": set_name, "model": model, "seed": seed, "amostra": 0, "alvo": np.nan,
                             "falsos_positivos": fpr, "detectado": recall})
                for size in SIZES:
                    draws = [rng.permutation(len(legit)) for _ in range(DRAWS)]
                    for target in TARGETS:
                        results = []
                        for order in draws:
                            limit = threshold_for(legit[order[:size]], target)
                            results.append(((legit[order[size:]] > limit).mean(), (ransom > limit).mean()))
                        fpr_new, recall_new = np.mean(results, axis=0)
                        rows.append({"set": set_name, "model": model, "seed": seed, "amostra": size,
                                     "alvo": target, "falsos_positivos": fpr_new, "detectado": recall_new})
    table = pd.DataFrame(rows)
    table["acuracia_balanceada"] = (table.detectado + 1 - table.falsos_positivos) / 2
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUTPUT_DIR / "metricas_por_seed.csv", index=False)
    summary = (table.fillna({"alvo": 0}).groupby(["set", "model", "amostra", "alvo"])
               [["falsos_positivos", "detectado", "acuracia_balanceada"]].mean().reset_index())
    summary.to_csv(OUTPUT_DIR / "resumo.csv", index=False)
    shown = ["CAMPOS", "CAMPOS_SEM_ORIGEM", "RANDOM_FOREST", "XCEPTION", "CNN+RNN", "GRU", "RNN"]
    with pd.option_context("display.width", 200):
        print(summary[summary.model.isin(shown)].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
