"""Teste estatístico das ablações da RNN, pareado por seed (P4).
Ver ../DECISOES.md (seção A4).

Pergunta: quais decisões melhoram de fato a RNN, e os blocos (D3) pesam mais que o
embedding (D2)? Cada configuração é treinada com as mesmas 20 seeds. Em cada seed a
divisão dos dados é a mesma para todas, então o teste usa a diferença por seed.

Definido ANTES de rodar, para não escolher o que der significativo:
  métrica       acurácia balanceada no teste, limiar 0,5
  seeds         42 a 61 (as cinco do experimento principal e mais quinze)
  comparações   as cinco de COMPARISONS, com ajuste de Holm
  teste         t pareado corrigido de Nadeau e Bengio (2003), bilateral, alfa = 0,05

Por que a correção: as seeds sorteiam treino e teste do mesmo conjunto de amostras, então
os resultados não são independentes. O t comum divide a variância por k; o corrigido a
multiplica por (1/k + n_teste/n_treino), que não vai a zero quando k cresce.

Uso (a partir da pasta experimento/, no ambiente torch):
    python analises/teste_estatistico.py
Configurações que já têm as 20 seeds salvas não são treinadas de novo.
"""

import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = EXPERIMENT_DIR / "results" / "analises" / "teste_estatistico"
SEEDS = list(range(42, 62))
METRIC = "balanced_accuracy"
ALPHA = 0.05

# Argumentos de main.py que desfazem uma decisão; os demais ficam no padrão (proposta).
CONFIGS = {
    "proposta": [],
    "sem_embedding": ["--representation", "scalar"],
    "sem_blocos": ["--chunk_size", "1"],
    "last_pooling": ["--pooling", "last"],
    "sem_clipping": ["--max_grad_norm", "0"],
}
# (A, B): diferença = A - B; positiva quando A é melhor.
COMPARISONS = [
    ("proposta", "sem_embedding"),
    ("proposta", "sem_blocos"),
    ("proposta", "last_pooling"),
    ("proposta", "sem_clipping"),
    ("sem_embedding", "sem_blocos"),  # positiva: tirar os blocos prejudica mais
]


def load_scores(name):
    """Métrica por seed, ou None se a configuração ainda não tem todas as seeds."""
    path = OUTPUT_DIR / name / "model_metrics.csv"
    if not path.exists():
        return None
    data = pd.read_csv(path)
    data = data[data.model == "RNN"].set_index("seed").sort_index()
    return data if list(data.index) == SEEDS else None


def train_if_missing(name, extra_args):
    if load_scores(name) is None:
        print(f"Treinando {name} ({len(SEEDS)} seeds)", flush=True)
        subprocess.run(
            [sys.executable, str(EXPERIMENT_DIR / "main.py"), "--models", "rnn", "--no_baselines", "--quiet",
             "--output_dir", str(OUTPUT_DIR / name), "--seeds", *map(str, SEEDS), *extra_args],
            check=True, cwd=EXPERIMENT_DIR, stdout=subprocess.DEVNULL,
        )
    return load_scores(name)


def corrected_paired_test(differences, test_train_ratio):
    """t pareado com a variância corrigida de Nadeau e Bengio (2003)."""
    d = np.asarray(differences, dtype=float)
    k, mean, std = len(d), d.mean(), d.std(ddof=1)
    standard_error = std * np.sqrt(1 / k + test_train_ratio)
    margin = stats.t.ppf(1 - ALPHA / 2, k - 1) * standard_error
    return {
        "mean_difference": mean,
        "std_difference": std,
        "ci_low": mean - margin,
        "ci_high": mean + margin,
        "p_corrected": 2 * stats.t.sf(abs(mean / standard_error), k - 1),
        # Só para referência: ignoram a dependência entre seeds e são otimistas.
        "p_uncorrected_t": stats.ttest_1samp(d, 0).pvalue,
        "p_wilcoxon": stats.wilcoxon(d).pvalue,
        "seeds_a_better": int((d > 0).sum()),
    }


def holm(p_values):
    """Ajuste de Holm: controla a chance de algum falso positivo no conjunto de comparações."""
    p = np.asarray(p_values, dtype=float)
    order = np.argsort(p)
    adjusted = np.maximum.accumulate(p[order] * (len(p) - np.arange(len(p))))
    result = np.empty_like(p)
    result[order] = np.minimum(adjusted, 1.0)
    return result


def main():
    runs = {name: train_if_missing(name, args) for name, args in CONFIGS.items()}
    scores = pd.DataFrame({name: data[METRIC] for name, data in runs.items()})

    # Tamanhos da divisão 70/15/15; o teste sai da matriz de confusão salva.
    confusion = ["true_negative", "false_positive", "false_negative", "true_positive"]
    n_test = int(runs["proposta"][confusion].iloc[0].sum())
    ratio = 0.15 / 0.70

    tests = pd.DataFrame([
        {"a": a, "b": b, **corrected_paired_test(scores[a] - scores[b], ratio)} for a, b in COMPARISONS
    ])
    tests["p_holm"] = holm(tests.p_corrected)
    tests["significant"] = tests.p_holm < ALPHA

    scores.to_csv(OUTPUT_DIR / "acuracia_balanceada_por_seed.csv")
    tests.to_csv(OUTPUT_DIR / "testes.csv", index=False)

    with pd.option_context("display.width", 220, "display.max_columns", 30):
        print(f"\nAcurácia balanceada, {len(SEEDS)} seeds, {n_test} amostras de teste por seed")
        print(scores.agg(["mean", "std", "min", "max"]).T.round(3))
        print("\nComparações pareadas (A - B)")
        print(tests.round(4).to_string(index=False))
    print(f"\nSaídas em {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
