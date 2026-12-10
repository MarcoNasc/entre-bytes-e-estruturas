"""Teste estatístico entre RNN, GRU e Random Forest (P4). Ver ../DECISOES.md (seção A6).

Pergunta: as diferenças entre os modelos são maiores que o ruído?

Definido ANTES de rodar o teste:
  comparações   as três da proposta P4: GRU x RNN, Random Forest x RNN, Random Forest x GRU
  métricas      acurácia balanceada (limiar 0,5) e AUC (não depende do limiar)
  teste         o mesmo de teste_estatistico.py (A4): t pareado corrigido de Nadeau e Bengio
                (2003), bilateral, alfa = 0,05
  ajuste        Holm sobre as 6 hipóteses (3 comparações x 2 métricas) de cada protocolo

Protocolos:
  principal     divisão aleatória 70/15/15, seeds 42 a 61 (20 divisões)
  familia       validação cruzada por família de divisao_por_familia.py (A5): 5 partes x 5
                repetições = 25 rodadas, com treino de 60% e teste de 20%

LSTM e regressão logística entram só na tabela descritiva, sem teste.

Uso (a partir da pasta experimento/, no ambiente torch; rode antes divisao_por_familia.py):
    python analises/comparacao_modelos.py
O treino do protocolo principal não se repete se as 20 seeds já estiverem salvas.
"""

import subprocess
import sys
from pathlib import Path

import pandas as pd

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.teste_estatistico import ALPHA, SEEDS, corrected_paired_test, holm  # noqa: E402
from src.evaluate import compute_metrics  # noqa: E402

OUTPUT_DIR = EXPERIMENT_DIR / "results" / "analises" / "comparacao_modelos"
FAMILY_PREDICTIONS = EXPERIMENT_DIR / "results" / "analises" / "divisao_por_familia" / "previsoes.csv"
MODELS = ["RNN", "LSTM", "GRU", "RANDOM_FOREST", "LOGREG"]
METRICS = ["balanced_accuracy", "auc"]
# (A, B): diferença = A - B; positiva quando A é melhor.
COMPARISONS = [("GRU", "RNN"), ("RANDOM_FOREST", "RNN"), ("RANDOM_FOREST", "GRU")]
# Razão teste/treino da correção de Nadeau e Bengio em cada protocolo.
TEST_TRAIN_RATIO = {"principal": 0.15 / 0.70, "familia": 0.20 / 0.60}


def load_main_protocol():
    """Uma linha por (seed, modelo). Treina todos os modelos só se faltar alguma seed."""
    directory = OUTPUT_DIR / "principal"
    path = directory / "model_metrics.csv"

    def load():
        if not path.exists():
            return None
        data = pd.read_csv(path)
        data = data[data.model.isin(MODELS)].rename(columns={"seed": "round"})
        complete = data.groupby("model")["round"].apply(lambda s: sorted(s) == SEEDS)
        return data if len(complete) == len(MODELS) and complete.all() else None

    if load() is None:
        print(f"Treinando os modelos ({len(SEEDS)} seeds)", flush=True)
        subprocess.run(
            [sys.executable, str(EXPERIMENT_DIR / "main.py"), "--quiet",
             "--output_dir", str(directory), "--seeds", *map(str, SEEDS)],
            check=True, cwd=EXPERIMENT_DIR, stdout=subprocess.DEVNULL,
        )
    return load()


def load_family_protocol():
    """Uma linha por (repetição e parte, modelo), a partir das previsões salvas na A5."""
    if not FAMILY_PREDICTIONS.exists():
        raise FileNotFoundError("Rode antes: python analises/divisao_por_familia.py")
    data = pd.read_csv(FAMILY_PREDICTIONS)
    data = data[data.protocol == "familia"]
    return pd.DataFrame([
        {"round": f"{seed}-{fold}", "model": model, **compute_metrics(g.label, g.probability)}
        for (seed, fold, model), g in data.groupby(["seed", "fold", "model"])
    ])


def compare(protocol, data):
    """Testes pareados de um protocolo, com Holm sobre todas as hipóteses dele."""
    rows = []
    for metric in METRICS:
        scores = data.pivot(index="round", columns="model", values=metric)
        assert not scores.isna().any().any(), f"rodadas sem par em {protocol}"
        for a, b in COMPARISONS:
            result = corrected_paired_test(scores[a] - scores[b], TEST_TRAIN_RATIO[protocol])
            result["rounds_a_better"] = result.pop("seeds_a_better")
            rows.append({"protocol": protocol, "metric": metric, "a": a, "b": b, "rounds": len(scores), **result})
    tests = pd.DataFrame(rows)
    tests["p_holm"] = holm(tests.p_corrected)
    tests["significant"] = tests.p_holm < ALPHA
    return tests


def main():
    protocols = {"principal": load_main_protocol(), "familia": load_family_protocol()}
    scores = pd.concat([d.assign(protocol=p) for p, d in protocols.items()])
    summary = scores.groupby(["protocol", "model"])[["balanced_accuracy", "recall", "auc"]].agg(["mean", "std"])
    tests = pd.concat([compare(p, d) for p, d in protocols.items()], ignore_index=True)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    scores[["protocol", "round", "model", "balanced_accuracy", "recall", "auc"]].to_csv(
        OUTPUT_DIR / "metricas_por_rodada.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "resumo.csv")
    tests.to_csv(OUTPUT_DIR / "testes.csv", index=False)

    with pd.option_context("display.width", 250, "display.max_columns", 30):
        print(summary.round(3))
        print("\nComparações pareadas (A - B)")
        print(tests.round(4).to_string(index=False))
    print(f"\nSaídas em {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
