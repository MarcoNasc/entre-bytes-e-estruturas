"""Busca de hiperparâmetros para Transformer e IRNN (P3, parcial). Ver ../DECISOES.md (seção A8).

Pergunta: o Transformer e a IRNN ficaram atrás em A7 por falta de ajuste?

A RNN e a GRU passam pela mesma busca, com o mesmo número de tentativas. Comparar modelos ajustados
com modelos sem ajuste daria vantagem a quem recebeu mais tentativas.

Definido ANTES de rodar:
  busca         12 configurações por modelo (GRIDS); a primeira é a padrão, usada em A7
  escolha       em cada rodada, a configuração de menor loss de VALIDAÇÃO daquela rodada; o teste
                não participa. Treinos que divergiram só são escolhidos se todos divergirem
  métricas      acurácia balanceada (limiar 0,5) e AUC no teste
  teste         t pareado corrigido de Nadeau e Bengio (2003), bilateral, alfa = 0,05 (como em A4)
  ajuste        Holm sobre todas as hipóteses (comparações x métricas) de cada protocolo

A escolha é por rodada, e não uma configuração única para todas, porque a validação de uma seed
contém amostras do teste de outra: uma escolha global deixaria o teste influenciar a busca.

Protocolos (mesmas divisões de A7):
  principal     divisão aleatória 70/15/15, seeds 42 a 61, 64 passos
  sem_blocos    o mesmo, com 1.024 passos: só RNN, IRNN e GRU
  familia       validação cruzada por família (5 partes x 5 repetições)

Aqui cada treino tem seu próprio gerador de lotes. Por isso a configuração padrão não repete
exatamente os números de A7, em que os modelos compartilhavam o gerador.

Uso (a partir da pasta experimento/, no ambiente torch):
    python analises/ajuste_hiperparametros.py [--workers 5]
Cada (protocolo, rodada, modelo) é salvo ao terminar; rodar de novo retoma do que falta.
"""

import argparse
import itertools
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd
import torch

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.divisao_por_familia import N_FOLDS, assign_folds, load_families  # noqa: E402
from analises.divisao_por_familia import SEEDS as FAMILY_SEEDS  # noqa: E402
from analises.teste_estatistico import ALPHA, SEEDS, corrected_paired_test, holm  # noqa: E402
from analises.vieses_redes import BATCH_SIZE, DATA_PATH, MODEL_CONFIG, TRAIN_CONFIG  # noqa: E402
from main import set_seed  # noqa: E402
from src.dataset import DatasetSplit, load_csv_dataset, make_dataloaders, split_dataset  # noqa: E402
from src.evaluate import compute_metrics, predict_probabilities  # noqa: E402
from src.models import build_model, count_parameters  # noqa: E402
from src.train import train_model  # noqa: E402

OUTPUT_DIR = EXPERIMENT_DIR / "results" / "analises" / "ajuste_hiperparametros"
METRICS = ["balanced_accuracy", "auc"]
TRAIN_OPTIONS = {"learning_rate", "max_grad_norm"}  # os demais hiperparâmetros são do modelo


def grid(**options):
    """Todas as combinações. O primeiro valor de cada opção é o padrão."""
    return [dict(zip(options, values)) for values in itertools.product(*options.values())]


# 12 configurações por modelo. As taxas do Transformer e da IRNN vão para baixo porque em A7 eles
# chegavam à melhor época muito cedo (médias de 5,6 e 7,0), sinal de passo grande demais.
# Na IRNN, o clipping mais forte e a identidade com escala < 1 atacam a divergência.
GRIDS = {
    "transformer": grid(learning_rate=[1e-3, 3e-4, 1e-4], dropout=[0.0, 0.2], num_layers=[1, 2]),
    "irnn": grid(learning_rate=[1e-3, 3e-4, 1e-4], max_grad_norm=[1.0, 0.1], recurrent_scale=[1.0, 0.9]),
    "gru": grid(learning_rate=[1e-3, 3e-3, 3e-4], dropout=[0.0, 0.2], num_layers=[1, 2]),
    "rnn": grid(learning_rate=[1e-3, 3e-3, 3e-4], dropout=[0.0, 0.2], num_layers=[1, 2]),
}
MODELS = {
    "principal": ["transformer", "irnn", "gru", "rnn"],
    "sem_blocos": ["irnn", "gru", "rnn"],
    "familia": ["transformer", "irnn", "gru", "rnn"],
}
# (A, B): diferença = A - B. "tuned" = escolhida pela validação; "default" = configuração de A7.
MAIN_COMPARISONS = [
    ("TRANSFORMER tuned", "GRU tuned"), ("IRNN tuned", "RNN tuned"),
    ("TRANSFORMER tuned", "TRANSFORMER default"), ("IRNN tuned", "IRNN default"),
]
COMPARISONS = {
    "principal": MAIN_COMPARISONS,
    "sem_blocos": [("IRNN tuned", "RNN tuned"), ("IRNN tuned", "GRU tuned"), ("IRNN tuned", "IRNN default")],
    "familia": MAIN_COMPARISONS,
}
TEST_TRAIN_RATIO = {"principal": 0.15 / 0.70, "sem_blocos": 0.15 / 0.70, "familia": 0.20 / 0.60}


def make_split(protocol, round_id, features, labels):
    if protocol != "familia":
        return split_dataset(features, labels, 0.15, 0.15, random_state=int(round_id)), int(round_id)
    seed, k = map(int, round_id.split("-"))
    folds = assign_folds(labels, load_families(features, labels), seed)["familia"]
    val_fold = (k + 1) % N_FOLDS
    te, va = folds == k, folds == val_fold
    tr = ~te & ~va
    return DatasetSplit(features[tr], labels[tr], features[va], labels[va], features[te], labels[te]), seed


def partial_path(protocol, round_id, model_name):
    return OUTPUT_DIR / "parciais" / f"{protocol}_{round_id}_{model_name}.csv"


def run_task(protocol, round_id, model_name):
    """Treina as 12 configurações de um modelo em uma rodada e salva uma linha por configuração."""
    torch.set_num_threads(1)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    split, seed = make_split(protocol, round_id, features, labels)
    rows = []
    for index, options in enumerate(GRIDS[model_name]):
        model_config = {**MODEL_CONFIG, **{k: v for k, v in options.items() if k not in TRAIN_OPTIONS}}
        train_config = {**TRAIN_CONFIG, **{k: v for k, v in options.items() if k in TRAIN_OPTIONS}}
        if protocol == "sem_blocos":
            model_config["chunk_size"] = 1
        loaders = make_dataloaders(split, BATCH_SIZE, model_config["representation"], 1024, seed)
        set_seed(seed)
        model = build_model(model_name, **model_config)
        start = time.perf_counter()
        history, best_epoch = train_model(model, loaders[0], loaders[1], device=device, verbose=False, **train_config)
        test_labels, probabilities = predict_probabilities(model, loaders[2], device)
        val_losses = [h["val_loss"] for h in history]
        rows.append({
            "protocol": protocol, "round": round_id, "model": model_name.upper(), "config": index, **options,
            # Loss da época restaurada; infinita se o treino divergiu antes de ter uma melhor época.
            "val_loss": val_losses[best_epoch - 1] if best_epoch else np.inf,
            "diverged": not np.isfinite(val_losses).all(), "best_epoch": best_epoch, "epochs_run": len(history),
            "parameters": count_parameters(model), "train_seconds": round(time.perf_counter() - start, 1),
            **compute_metrics(test_labels, probabilities),
        })
    save_partial(pd.DataFrame(rows), partial_path(protocol, round_id, model_name))


def save_partial(dataframe, path, attempts=5):
    """Só vira .csv quando está completo. A sincronização da pasta pode bloquear o arquivo por
    um instante no Windows; nesse caso, tenta de novo em vez de perder os 12 treinos."""
    temporary = path.with_suffix(".tmp")
    for attempt in range(attempts):
        try:
            dataframe.to_csv(temporary, index=False)
            temporary.replace(path)
            return
        except OSError:
            if attempt == attempts - 1:
                raise
            time.sleep(2)


def all_tasks():
    rounds = {
        "principal": [str(s) for s in SEEDS],
        "sem_blocos": [str(s) for s in SEEDS],
        "familia": [f"{s}-{k}" for s in FAMILY_SEEDS for k in range(N_FOLDS)],
    }
    return [(p, r, m) for p in MODELS for r in rounds[p] for m in MODELS[p]]


def select_by_validation(runs):
    """Uma linha por (protocolo, rodada, modelo): a escolhida pela validação e a padrão."""
    ordered = runs.sort_values(["diverged", "val_loss", "config"])
    tuned = ordered.groupby(["protocol", "round", "model"], as_index=False).first()
    default = runs[runs.config == 0]
    return pd.concat([
        tuned.assign(variant=tuned.model + " tuned"), default.assign(variant=default.model + " default"),
    ], ignore_index=True)


def compare(protocol, selected):
    data = selected[selected.protocol == protocol]
    rows = []
    for metric in METRICS:
        scores = data.pivot(index="round", columns="variant", values=metric)
        assert not scores.isna().any().any(), f"rodadas sem par em {protocol}"
        for a, b in COMPARISONS[protocol]:
            result = corrected_paired_test(scores[a] - scores[b], TEST_TRAIN_RATIO[protocol])
            result["rounds_a_better"] = result.pop("seeds_a_better")
            rows.append({"protocol": protocol, "metric": metric, "a": a, "b": b, "rounds": len(scores), **result})
    tests = pd.DataFrame(rows)
    tests["p_holm"] = holm(tests.p_corrected)
    tests["significant"] = tests.p_holm < ALPHA
    return tests


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=5, help="Treinos simultâneos.")
    args = parser.parse_args()

    (OUTPUT_DIR / "parciais").mkdir(parents=True, exist_ok=True)
    tasks = all_tasks()
    pending = [t for t in tasks if not partial_path(*t).exists()]
    print(f"{len(tasks)} tarefas de 12 treinos, {len(pending)} pendentes", flush=True)
    with ProcessPoolExecutor(args.workers) as pool:
        futures = [pool.submit(run_task, *t) for t in pending]
        for done, future in enumerate(as_completed(futures), 1):
            future.result()  # repassa qualquer erro do processo
            if done % 20 == 0:
                print(f"{done}/{len(pending)}", flush=True)

    runs = pd.concat([pd.read_csv(partial_path(*t), dtype={"round": str}) for t in tasks], ignore_index=True)
    selected = select_by_validation(runs)
    summary = selected.groupby(["protocol", "variant"])[[*METRICS, "recall"]].agg(["mean", "std"])
    tests = pd.concat([compare(p, selected) for p in MODELS], ignore_index=True)
    divergences = runs.groupby(["protocol", "model", "config"]).diverged.sum().unstack("config")
    chosen = selected[selected.variant.str.endswith("tuned")]
    choices = chosen.groupby(["protocol", "model", "config"]).size().unstack("config", fill_value=0)

    runs.to_csv(OUTPUT_DIR / "todas_as_configuracoes.csv", index=False)
    selected.to_csv(OUTPUT_DIR / "selecionadas.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "resumo.csv")
    tests.to_csv(OUTPUT_DIR / "testes.csv", index=False)
    divergences.to_csv(OUTPUT_DIR / "divergencias.csv")
    choices.to_csv(OUTPUT_DIR / "configuracoes_escolhidas.csv")

    with pd.option_context("display.width", 250, "display.max_columns", 30, "display.max_rows", 100):
        print(summary.round(3))
        print("\nTreinos que divergiram, por configuração\n", divergences)
        print("\nVezes em que cada configuração foi escolhida\n", choices)
        for name, options in GRIDS.items():
            print(f"\n{name}", *[f"  {i}: {o}" for i, o in enumerate(options)], sep="\n")
        print("\nComparações pareadas (A - B)")
        print(tests.round(4).to_string(index=False))
    print(f"\nSaídas em {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
