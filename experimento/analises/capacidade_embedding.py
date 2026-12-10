"""O ganho do embedding vem da representação ou de ter mais parâmetros? (P6b). Ver ../DECISOES.md (seção A13).

Em A4, tirar o embedding da RNN (D2) custou 8,8 pontos, mas também reduziu os parâmetros de 14.529
para 5.313. Aqui as duas coisas variam em separado, mudando o tamanho do estado oculto:

                    poucos parâmetros       muitos parâmetros
  byte escalar      h = 64  (5.313)         h = 112 (14.673)
  embedding         h = 21  (5.241)         h = 64  (14.529, a proposta)

Definido ANTES de rodar:
  seeds         42 a 61, com a mesma divisão para as quatro configurações
  épocas        até 300, com a mesma parada antecipada (15). Com o limite de 100 de A4, o byte escalar ainda
                melhorava perto do fim em algumas seeds. A proposta para bem antes (época 65 no máximo)
  métricas      acurácia balanceada (a de A4) e AUC
  comparações   as quatro de COMPARISONS
  teste         t pareado corrigido de A4, com Holm sobre as 8 hipóteses (4 comparações x 2 métricas)

Uso (a partir de experimento/, ambiente torch):
    python analises/capacidade_embedding.py
"""

import subprocess
import sys
from pathlib import Path

import pandas as pd

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.teste_estatistico import ALPHA, SEEDS, corrected_paired_test, holm  # noqa: E402

OUTPUT_DIR = EXPERIMENT_DIR / "results" / "analises" / "capacidade_embedding"
METRICS = ["balanced_accuracy", "auc"]
CONFIGS = {
    "escalar_pequeno": ["--representation", "scalar", "--hidden_size", "64"],
    "escalar_grande": ["--representation", "scalar", "--hidden_size", "112"],
    "embedding_pequeno": ["--representation", "embedding", "--hidden_size", "21"],
    "embedding_grande": ["--representation", "embedding", "--hidden_size", "64"],
}
# (A, B): diferença = A - B; positiva quando A é melhor.
COMPARISONS = [
    ("embedding_grande", "escalar_grande"),    # representação, com muitos parâmetros
    ("embedding_pequeno", "escalar_pequeno"),  # representação, com poucos parâmetros
    ("escalar_grande", "escalar_pequeno"),     # capacidade, com byte escalar
    ("embedding_grande", "embedding_pequeno"),  # capacidade, com embedding
]


def load_or_train(name, extra_args):
    path = OUTPUT_DIR / name / "model_metrics.csv"
    if not path.exists():
        print(f"Treinando {name} ({len(SEEDS)} seeds)", flush=True)
        subprocess.run(
            [sys.executable, str(EXPERIMENT_DIR / "main.py"), "--models", "rnn", "--no_baselines", "--quiet",
             "--epochs", "300", "--output_dir", str(OUTPUT_DIR / name), "--seeds", *map(str, SEEDS), *extra_args],
            check=True, cwd=EXPERIMENT_DIR, stdout=subprocess.DEVNULL,
        )
    data = pd.read_csv(path).set_index("seed").sort_index()
    assert list(data.index) == SEEDS, f"seeds incompletas em {name}; apague a pasta e rode de novo"
    return data


def main():
    runs = {name: load_or_train(name, args) for name, args in CONFIGS.items()}
    scores = pd.concat(runs, names=["config"]).reset_index()
    summary = scores.groupby("config", sort=False).agg(
        parameters=("parameters", "first"),
        balanced_accuracy_mean=("balanced_accuracy", "mean"), balanced_accuracy_std=("balanced_accuracy", "std"),
        auc_mean=("auc", "mean"), auc_std=("auc", "std"),
        best_epoch_median=("best_epoch", "median"), epochs_run_max=("epochs_run", "max"),
    )
    rows = []
    for metric in METRICS:
        table = scores.pivot(index="seed", columns="config", values=metric)
        for a, b in COMPARISONS:
            rows.append({"metric": metric, "a": a, "b": b, **corrected_paired_test(table[a] - table[b], 0.15 / 0.70)})
    tests = pd.DataFrame(rows)
    tests["p_holm"] = holm(tests.p_corrected)
    tests["significant"] = tests.p_holm < ALPHA

    scores.to_csv(OUTPUT_DIR / "metricas_por_seed.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "resumo.csv")
    tests.to_csv(OUTPUT_DIR / "testes.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 30):
        print(summary.round(3))
        print("\nComparações pareadas (A - B)\n", tests.round(4).to_string(index=False))
    print(f"\nSaídas em {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
