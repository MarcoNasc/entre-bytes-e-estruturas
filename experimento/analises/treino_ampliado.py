"""Treino com o RanDS: o que muda quando há mais dados e mais variedade (A24 a A27).
Ver ../DECISOES.md. Os conjuntos vêm de extrair_testes_externos.py.

Definido ANTES de rodar. O MarauderMap, o Goodware Dataset e o conjunto de 2024 NUNCA entram em
treino nem em validação. Critério de parada "tcc" (D5), mesmos hiperparâmetros de A21.

  ampliado       (A24) treino = dataset original + ransomwares e programas legítimos do RanDS. Cada
                 base é dividida 70/15/15 separadamente, e o teste do original é o mesmo de sempre.
                 Seeds 42 a 44. Todos os modelos; a Xception por último, por ser a mais lenta.
                 Testes: original (15%), RanDS (15%), outras fontes e 2024.
                 "Antes" são os mesmos modelos treinados só no original (A21), nos mesmos arquivos.
  outro_malware  (A25) o mesmo, com os outros malwares do RanDS (70/15/15) na classe "não é
                 ransomware". Seeds 42 a 44. Compara com os modelos de "ampliado", mesma divisão.
  tempo          (A27) só RanDS. Treino e validação com arquivos até 2022; teste no passado (15% do
                 período, fora do treino) e no futuro (2023 a 2025). Seeds 42 a 44.
  familias       (A26) só RanDS (o original repete famílias com outros nomes). Validação cruzada de
                 5 partes em que cada família de ransomware fica inteira numa parte; o controle são 5
                 partes aleatórias. Seed 42.
  modelos        em outro_malware, tempo e familias: SUBSET.

Uso (a partir de experimento/, ambiente torch, depois de testes_externos.py):
    python analises/treino_ampliado.py                 treina o que falta
    python analises/treino_ampliado.py --plano         só mostra o tamanho de cada rodada
    python analises/treino_ampliado_resumo.py          monta as tabelas
Cada previsão é salva ao terminar (todas as amostras, na ordem de load_pool); rodar de novo retoma.
"""

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.model_selection import StratifiedKFold, train_test_split
from torch.utils.data import DataLoader, TensorDataset

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises import teste_externo_2024  # noqa: E402
from analises.testes_externos import (CNN_MODELS, FORESTS, NETWORKS, ORIGIN_FIELDS,  # noqa: E402
                                      decode_fields_padded, load_external)
from analises.vieses_redes import BATCH_SIZE, DATA_PATH, MODEL_CONFIG, TRAIN_CONFIG  # noqa: E402
from main import set_seed  # noqa: E402
from src.baselines import build_baselines  # noqa: E402
from src.dataset import DatasetSplit, load_csv_dataset, make_dataloaders, split_dataset, to_model_tensor  # noqa: E402
from src.evaluate import predict_probabilities  # noqa: E402
from src.models import build_model  # noqa: E402
from src.train import train_model  # noqa: E402

OUTPUT_DIR = EXPERIMENT_DIR / "results" / "analises" / "treino_ampliado"
OLD_DIR = EXPERIMENT_DIR / "results" / "analises" / "testes_externos" / "parciais"
OLD_WEIGHTS = EXPERIMENT_DIR / "models" / "testes_externos"
WEIGHTS_DIR = EXPERIMENT_DIR / "models" / "treino_ampliado"
SEEDS = [42, 43, 44]
FAST_NETWORKS = [n.upper() for n in NETWORKS if n != "xception"]
ALL_FAST = FORESTS + FAST_NETWORKS
SUBSET = ["RANDOM_FOREST", "CAMPOS", "CAMPOS_SEM_ORIGEM", "RNN", "GRU", "CONV_LSTM", "CNN_PEQUENA"]
LAST_OLD_YEAR = 2022
N_FOLDS = 5


def load_pool():
    """Todas as amostras num só lugar: original, bases externas e conjunto de 2024."""
    original, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    x_ext, info = load_external()
    x_2024, y_2024, info_2024 = teste_externo_2024.load_external(original)
    features = np.concatenate([original, x_ext, x_2024])
    meta = pd.concat([
        pd.DataFrame({"source": "original", "label": labels, "family": "", "year": np.nan}),
        info[["source", "label", "family", "year"]],
        pd.DataFrame({"source": "2024", "label": y_2024, "family": "", "year": np.nan}),
    ], ignore_index=True)
    fields = decode_fields_padded(original)
    columns = list(fields.columns)
    external_fields = np.load(EXPERIMENT_DIR / "data" / "processed" / "externos_campos.npy")
    all_fields = np.concatenate([fields.to_numpy(), external_fields, decode_fields_padded(x_2024).to_numpy()])
    keep = [i for i, c in enumerate(columns) if c not in ORIGIN_FIELDS]
    assert len(features) == len(meta) == len(all_fields)
    return features, meta, all_fields, keep


def indices(meta, source, *labels):
    return np.flatnonzero((meta.source == source) & meta.label.isin(labels))


def split_indices(index, labels, seed):
    """70/15/15 estratificado, sobre posições do conjunto geral."""
    s = split_dataset(index.reshape(-1, 1), labels[index], random_state=seed)
    return s.x_train[:, 0], s.x_val[:, 0], s.x_test[:, 0]


def family_folds(meta, ransomware):
    """Cada família inteira numa parte; as maiores primeiro, sempre na parte com menos amostras."""
    counts = meta.family.iloc[ransomware].value_counts()
    totals, fold_of = np.zeros(N_FOLDS), {}
    for family, size in sorted(counts.items(), key=lambda item: (-item[1], item[0])):
        k = int(totals.argmin())
        fold_of[family] = k
        totals[k] += size
    return meta.family.iloc[ransomware].map(fold_of).to_numpy()


def plan(meta):
    """{(experimento, rodada): dict(train, val, seed, models, e os índices de teste)}."""
    labels = (meta.label == 1).to_numpy(np.int64)  # 1 = ransomware; outro malware conta como 0
    original = indices(meta, "original", 0, 1)
    rands = indices(meta, "rands", 0, 1)
    others = indices(meta, "rands", 2)
    runs = {}
    for seed in SEEDS:
        o_train, o_val, o_test = split_indices(original, labels, seed)
        r_train, r_val, r_test = split_indices(rands, labels, seed)
        m_train, m_rest = train_test_split(others, test_size=0.30, random_state=seed)
        m_val, m_test = train_test_split(m_rest, test_size=0.50, random_state=seed)
        tests = {"original": o_test, "rands": r_test, "outro_malware": m_test}
        runs["ampliado", seed] = dict(train=np.r_[o_train, r_train], val=np.r_[o_val, r_val], seed=seed,
                                      models=ALL_FAST, tests=tests)
        runs["outro_malware", seed] = dict(train=np.r_[o_train, r_train, m_train],
                                           val=np.r_[o_val, r_val, m_val], seed=seed, models=SUBSET, tests=tests)
        old = rands[meta.year.iloc[rands].to_numpy() <= LAST_OLD_YEAR]
        new = rands[meta.year.iloc[rands].to_numpy() > LAST_OLD_YEAR]
        t_train, t_val, t_test = split_indices(old, labels, seed)
        runs["tempo", seed] = dict(train=t_train, val=t_val, seed=seed, models=SUBSET,
                                   tests={"passado": t_test, "futuro": new})
    ransomware = indices(meta, "rands", 1)
    goodware = indices(meta, "rands", 0)
    by_family = np.full(len(meta), -1)
    by_family[ransomware] = family_folds(meta, ransomware)
    order = np.random.default_rng(42).permutation(len(goodware))  # programas legítimos: partes aleatórias
    for k in range(N_FOLDS):
        by_family[goodware[order[k::N_FOLDS]]] = k
    random = np.full(len(meta), -1)
    for k, (_, test) in enumerate(StratifiedKFold(N_FOLDS, shuffle=True, random_state=42).split(rands, labels[rands])):
        random[rands[test]] = k
    for protocol, fold in [("familias", by_family), ("aleatorio", random)]:
        for k in range(N_FOLDS):
            rest, test = rands[fold[rands] != k], rands[fold[rands] == k]
            train, val = train_test_split(rest, test_size=0.15, random_state=42, stratify=labels[rest])
            runs[protocol, k] = dict(train=train, val=val, seed=42, models=SUBSET, tests={"teste": test})
    for run in runs.values():
        assert not set(run["train"]) & set(run["val"])
        for test in run["tests"].values():
            assert not (set(run["train"]) | set(run["val"])) & set(test)
        assert set(meta.source.iloc[np.r_[run["train"], run["val"]]]) <= {"original", "rands"}
    return runs, labels


def partial(experiment, run, model):
    return OUTPUT_DIR / "parciais" / f"{experiment}_{run}_{model}.npy"


def save(path, probabilities):
    if not np.isfinite(probabilities).all():
        raise FloatingPointError(f"previsões inválidas em {path.name}")
    temporary = path.with_name(path.stem + ".tmp.npy")
    np.save(temporary, probabilities.astype(np.float32))
    temporary.replace(path)


def train_one(experiment, run_id, run, model_name, features, labels, fields, keep, eval_data, device):
    path = partial(experiment, run_id, model_name)
    if path.exists():
        return
    start = time.perf_counter()
    train, val, seed = run["train"], run["val"], run["seed"]
    if model_name in FORESTS:
        matrix = {"CAMPOS": fields, "CAMPOS_SEM_ORIGEM": fields[:, keep]}.get(model_name)
        if matrix is None:
            matrix = features
        base = "LOGREG" if model_name == "LOGREG" else "RANDOM_FOREST"
        model = build_baselines(seed)[base].fit(matrix[train].astype(float), labels[train])
        probabilities = np.concatenate([model.predict_proba(matrix[i:i + 10000].astype(float))[:, 1]
                                        for i in range(0, len(matrix), 10000)])
        note = ""
    else:
        name = model_name.lower()
        empty = features[:1], labels[:1]
        loaders = make_dataloaders(
            DatasetSplit(features[train], labels[train], features[val], labels[val], *empty),
            BATCH_SIZE, MODEL_CONFIG["representation"], 1024, seed)
        set_seed(seed)
        model = build_model(name, **MODEL_CONFIG)
        options = ({"optimizer_name": "adamax", "max_grad_norm": 0} if name in CNN_MODELS
                   else {"optimizer_name": "adam", "max_grad_norm": 1.0})
        history, best_epoch = train_model(model, loaders[0], loaders[1], device=device, verbose=False,
                                          **{**TRAIN_CONFIG, **options})
        probabilities = predict_probabilities(model, DataLoader(eval_data, batch_size=128), device)[1]
        torch.save(model.state_dict(), WEIGHTS_DIR / f"{experiment}_{run_id}_{name}.pt")
        note = f", {len(history)} épocas (melhor {best_epoch})"
        del model
        torch.cuda.empty_cache()
    save(path, probabilities)
    print(f"{experiment} {run_id} {model_name}: {time.perf_counter() - start:.0f} s{note}", flush=True)


def predict_before(features, meta, fields, keep, eval_data, device):
    """Os modelos de A21 (só o original) aplicados a TODAS as amostras, para o "antes" de A24."""
    original, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    all_labels = meta.label.to_numpy()
    for seed in SEEDS:
        index = np.arange(len(labels))
        train = split_indices(index, labels, seed)[0]
        for model_name in ALL_FAST + ["XCEPTION"]:
            path = partial("antes", seed, model_name)
            if path.exists():
                continue
            if model_name in FORESTS:
                matrix = {"CAMPOS": fields, "CAMPOS_SEM_ORIGEM": fields[:, keep]}.get(model_name)
                if matrix is None:
                    matrix = features
                base = "LOGREG" if model_name == "LOGREG" else "RANDOM_FOREST"
                model = build_baselines(seed)[base].fit(matrix[train].astype(float), all_labels[train])
                probabilities = np.concatenate([model.predict_proba(matrix[i:i + 10000].astype(float))[:, 1]
                                                for i in range(0, len(matrix), 10000)])
            else:
                name = model_name.lower()
                model = build_model(name, **MODEL_CONFIG)
                model.load_state_dict(torch.load(OLD_WEIGHTS / f"{seed}_{name}.pt", map_location="cpu",
                                                 weights_only=True))
                model.to(device)
                probabilities = predict_probabilities(model, DataLoader(eval_data, batch_size=128), device)[1]
                del model
                torch.cuda.empty_cache()
            # Confere com o que A21 salvou: o teste interno seguido das bases externas.
            old = np.load(OLD_DIR / f"{seed}_{model_name}.npy")
            test = split_indices(index, labels, seed)[2]
            now = probabilities[np.r_[test, np.arange(len(labels), len(labels) + len(old) - len(test))]]
            agreement = np.mean((now >= 0.5) == (old >= 0.5))
            assert agreement > 0.999, f"'antes' não repete A21: {seed} {model_name} {agreement:.4f}"
            save(path, probabilities)
        print(f"antes {seed}: pronto", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--plano", action="store_true")
    args = parser.parse_args()
    (OUTPUT_DIR / "parciais").mkdir(parents=True, exist_ok=True)
    WEIGHTS_DIR.mkdir(parents=True, exist_ok=True)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    features, meta, fields, keep = load_pool()
    runs, labels = plan(meta)
    for (experiment, run_id), run in runs.items():
        sizes = ", ".join(f"{n} {len(i)}" for n, i in run["tests"].items())
        print(f"{experiment} {run_id}: treino {len(run['train'])} ({labels[run['train']].mean():.0%} ransomware), "
              f"validação {len(run['val'])}, teste: {sizes}")
    if args.plano:
        return
    eval_data = TensorDataset(to_model_tensor(features, MODEL_CONFIG["representation"], 1024),
                              torch.zeros(len(features)))
    predict_before(features, meta, fields, keep, eval_data, device)
    context = (features, labels, fields, keep, eval_data, device)
    order = ["ampliado", "outro_malware", "tempo", "familias", "aleatorio"]
    for experiment in order:
        for (name, run_id), run in runs.items():
            if name == experiment:
                for model_name in run["models"]:
                    train_one(name, run_id, run, model_name, *context)
        print(f"== {experiment} concluído", flush=True)
    for seed in SEEDS:
        train_one("ampliado", seed, runs["ampliado", seed], "XCEPTION", *context)
    print("== tudo concluído", flush=True)


if __name__ == "__main__":
    main()
