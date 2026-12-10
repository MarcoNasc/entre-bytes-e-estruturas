"""Todos os modelos treinados no dataset original e testados em dados de outros grupos (A21 e A22).
Ver ../DECISOES.md (seções A21 e A22). Os conjuntos vêm de extrair_testes_externos.py.

Perguntas:
  A21  o que os modelos aprenderam no dataset original vale para ransomwares e programas legítimos
       coletados por outros grupos?
  A22  eles também acusam outros tipos de malware, ou o que aprenderam é específico de ransomware?

Definido ANTES de rodar:
  treino       o do experimento principal: dataset original sem duplicatas, 70/15/15, seeds 42 a 61,
               critério de parada "tcc" (D5). Nada é ajustado nos dados externos
  modelos      LOGREG, RANDOM_FOREST, CAMPOS, CAMPOS_SEM_ORIGEM (A11), RNN, LSTM, GRU, IRNN, BILSTM,
               BIGRU, TRANSFORMER (A7), XCEPTION (A14), CONV_RNN, CONV_LSTM, CONV_GRU, CNN+RNN,
               CNN+LSTM, CNN+GRU (A15) e CNN_PEQUENA (A16)
  conjuntos    interno        os 15% de teste da divisão original (controle: repete A6, A7 e A14)
               rands          ransomwares e programas legítimos do RanDS
               outras_fontes  ransomwares do MarauderMap e programas legítimos do Goodware Dataset
  métricas     acurácia balanceada (limiar 0,5), recall, especificidade, AUC e recall com 5% de
               falsos positivos
  por família  recall em cada família com pelo menos 20 amostras e a média entre elas (macro), porque
               poucas famílias concentram a maior parte das amostras
  recortes     32 e 64 bits; com e sem seção UPX; sem as amostras a até 32 bytes de alguma do
               dataset original (quase-duplicatas, o corte de A20)
  comparações  as de COMPARISONS, por bootstrap pareado da acurácia balanceada: sorteia famílias
               inteiras de ransomware (no MarauderMap, que não tem família, amostras) e programas
               legítimos um a um; a métrica de cada sorteio é a média das 20 seeds
  A22          taxa de detecção em outros malwares (só famílias confirmadas em
               familias_outros_malwares.csv), por tipo e por família, ao lado do recall em
               ransomware e da taxa de falsos positivos do mesmo conjunto (RanDS); e a AUC
               ransomware x outro malware, que mede se o modelo separa os dois

Uso (a partir de experimento/, ambiente torch, depois de extrair_testes_externos.py):
    python analises/testes_externos.py                 treina o que falta e analisa
    python analises/testes_externos.py --seeds 42      só uma seed (para conferir)
    python analises/testes_externos.py --resumo        só analisa as seeds completas
Cada modelo de cada seed é salvo ao terminar; rodar de novo retoma do que falta. Os pesos das redes
ficam em models/testes_externos/, para avaliar um conjunto novo sem treinar de novo (os modelos
clássicos retreinam em segundos).
"""

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import roc_auc_score, roc_curve
from torch.utils.data import DataLoader, TensorDataset

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.vieses_redes import BATCH_SIZE, DATA_PATH, MODEL_CONFIG, TRAIN_CONFIG  # noqa: E402
from main import set_seed  # noqa: E402
from src.baselines import build_baselines  # noqa: E402
from src.dataset import DatasetSplit, load_csv_dataset, make_dataloaders, split_dataset, to_model_tensor  # noqa: E402
from src.evaluate import predict_probabilities  # noqa: E402
from src.models import build_model  # noqa: E402
from src.pe_fields import decode_row  # noqa: E402
from src.train import train_model  # noqa: E402

PROCESSED_DIR = EXPERIMENT_DIR / "data" / "processed"
OUTPUT_DIR = EXPERIMENT_DIR / "results" / "analises" / "testes_externos"
WEIGHTS_DIR = EXPERIMENT_DIR / "models" / "testes_externos"
SEEDS = list(range(42, 62))
FORESTS = ["LOGREG", "RANDOM_FOREST", "CAMPOS", "CAMPOS_SEM_ORIGEM"]
NETWORKS = ["rnn", "lstm", "gru", "irnn", "bilstm", "bigru", "transformer",
            "conv_rnn", "conv_lstm", "conv_gru", "cnn_pequena", "xception"]
CNN_MODELS = {"cnn_pequena", "xception"}  # receita da CNN: Adamax sem clipping (A14)
MEANS = {"CNN+RNN": "RNN", "CNN+LSTM": "LSTM", "CNN+GRU": "GRU"}  # média com a Xception (A15)
ORIGIN_FIELDS = ["linker", "linker_major", "timestamp", "dll_characteristics", "os_major", "subsystem_major"]
COMPARISONS = [("GRU", "RNN"), ("RANDOM_FOREST", "RNN"), ("RANDOM_FOREST", "GRU"),
               ("CAMPOS", "RANDOM_FOREST"), ("CAMPOS", "GRU"), ("CAMPOS", "XCEPTION"),
               ("XCEPTION", "GRU"), ("XCEPTION", "RANDOM_FOREST"), ("CNN_PEQUENA", "XCEPTION"),
               ("CONV_GRU", "GRU"), ("CNN+GRU", "XCEPTION"), ("TRANSFORMER", "GRU")]
METRICS = ["balanced_accuracy", "recall", "specificity", "auc", "recall_fpr_5"]
MIN_FAMILY = 20
NEAR_DUPLICATE = 32
N_BOOTSTRAP = 2000


def decode_fields_padded(features):
    """Os 41 campos de src/pe_fields.py. Em cabeçalhos externos, a tabela de seções pode passar dos
    1.024 bytes; completar com zeros evita erro de índice e não muda o valor dos demais."""
    padded = np.zeros(2048, dtype=np.uint8)
    rows = []
    for row in features:
        padded[:1024] = row
        rows.append(decode_row(padded))
    return pd.DataFrame(rows).astype(float)


def load_external():
    features = np.load(PROCESSED_DIR / "externos_headers.npy")
    info = pd.read_csv(PROCESSED_DIR / "externos_metadados.csv")
    info["family"] = info.family.fillna("").replace({"njrat": "bladabindi"})
    assert len(features) == len(info)
    return features, info


def prepare():
    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    x_ext, info = load_external()
    cache = PROCESSED_DIR / "externos_campos.npy"
    if not cache.exists() or len(np.load(cache, mmap_mode="r")) != len(x_ext):
        print("Decodificando os campos dos conjuntos externos...", flush=True)
        np.save(cache, decode_fields_padded(x_ext).to_numpy())
    fields, external_fields = decode_fields_padded(features), np.load(cache)
    keep = [i for i, c in enumerate(fields.columns) if c not in ORIGIN_FIELDS]
    inputs = {
        "LOGREG": (features.astype(float), x_ext),
        "RANDOM_FOREST": (features.astype(float), x_ext),
        "CAMPOS": (fields.to_numpy(), external_fields),
        "CAMPOS_SEM_ORIGEM": (fields.to_numpy()[:, keep], external_fields[:, keep]),
    }
    return features, labels, x_ext, info, inputs


def save_predictions(path, probabilities):
    if not np.isfinite(probabilities).all():
        raise FloatingPointError(f"previsões inválidas em {path.name}")
    temporary = path.with_name(path.stem + ".tmp.npy")
    np.save(temporary, probabilities.astype(np.float32))
    temporary.replace(path)


def run_seed(seed, features, labels, x_ext, inputs, device):
    """Treina o que falta nesta seed. Cada arquivo salvo tem o teste interno seguido do externo."""
    index = np.arange(len(labels)).reshape(-1, 1)
    positions = split_dataset(index, labels, random_state=seed)
    train, validation, test = (p[:, 0] for p in (positions.x_train, positions.x_val, positions.x_test))
    split = split_dataset(features, labels, random_state=seed)
    assert np.array_equal(features[test], split.x_test)

    for name in FORESTS:
        path = OUTPUT_DIR / "parciais" / f"{seed}_{name}.npy"
        if path.exists():
            continue
        original, external = inputs[name]
        base = "LOGREG" if name == "LOGREG" else "RANDOM_FOREST"
        model = build_baselines(seed)[base].fit(original[train], labels[train])
        parts = [original[test]]
        parts += [external[i:i + 20000].astype(float) for i in range(0, len(external), 20000)]
        probabilities = np.concatenate([model.predict_proba(p)[:, 1] for p in parts])
        save_predictions(path, probabilities)

    x_eval = np.concatenate([split.x_test, x_ext])
    eval_data = TensorDataset(to_model_tensor(x_eval, MODEL_CONFIG["representation"], 1024), torch.zeros(len(x_eval)))
    for name in NETWORKS:
        path = OUTPUT_DIR / "parciais" / f"{seed}_{name.upper()}.npy"
        if path.exists():
            continue
        loaders = make_dataloaders(
            DatasetSplit(features[train], labels[train], features[validation], labels[validation],
                         features[test], labels[test]), BATCH_SIZE, MODEL_CONFIG["representation"], 1024, seed)
        set_seed(seed)
        model = build_model(name, **MODEL_CONFIG)
        options = ({"optimizer_name": "adamax", "max_grad_norm": 0} if name in CNN_MODELS
                   else {"optimizer_name": "adam", "max_grad_norm": 1.0})
        start = time.perf_counter()
        _, best_epoch = train_model(model, loaders[0], loaders[1], device=device, verbose=False,
                                    **{**TRAIN_CONFIG, **options})
        seconds = time.perf_counter() - start
        probabilities = predict_probabilities(model, DataLoader(eval_data, batch_size=128), device)[1]
        torch.save(model.state_dict(), WEIGHTS_DIR / f"{seed}_{name}.pt")
        save_predictions(path, probabilities)
        print(f"seed {seed} {name}: melhor época {best_epoch}, treino {seconds:.0f} s, "
              f"total {time.perf_counter() - start:.0f} s", flush=True)
        del model
        torch.cuda.empty_cache()


def load_predictions(seeds, labels, info):
    """{modelo: matriz (seeds, amostras externas)} e {modelo: lista de (rótulos, probabilidades) internos}."""
    names = FORESTS + [n.upper() for n in NETWORKS]
    external, internal = {n: [] for n in names}, {n: [] for n in names}
    for seed in seeds:
        test = split_dataset(np.arange(len(labels)).reshape(-1, 1), labels, random_state=seed).x_test[:, 0]
        for n in names:
            p = np.load(OUTPUT_DIR / "parciais" / f"{seed}_{n}.npy")
            assert len(p) == len(test) + len(info), f"tamanho errado: {seed} {n}"
            internal[n].append((labels[test], p[:len(test)]))
            external[n].append(p[len(test):])
    external = {n: np.stack(v) for n, v in external.items()}
    for mean, recurrent in MEANS.items():
        external[mean] = (external["XCEPTION"] + external[recurrent]) / 2
        internal[mean] = [(y, (a + b) / 2) for (y, a), (_, b) in zip(internal["XCEPTION"], internal[recurrent])]
    return external, internal


def metrics_of(y, p):
    predicted = p >= 0.5
    recall, specificity = predicted[y == 1].mean(), 1 - predicted[y == 0].mean()
    fpr, tpr, _ = roc_curve(y, p)
    return {"balanced_accuracy": (recall + specificity) / 2, "recall": recall, "specificity": specificity,
            "auc": roc_auc_score(y, p), "recall_fpr_5": float(tpr[fpr <= 0.05].max())}


def test_sets(info):
    """{nome: (índices de ransomware, índices de programas legítimos)}."""
    def pick(source, label):
        return np.flatnonzero((info.source == source) & (info.label == label))
    return {"rands": (pick("rands", 1), pick("rands", 0)),
            "outras_fontes": (pick("maraudermap", 1), pick("goodware_ds", 0))}


def per_seed_metrics(external, internal, info, seeds):
    rows = []
    for model, matrix in external.items():
        for k, seed in enumerate(seeds):
            rows.append({"set": "interno", "model": model, "seed": seed, **metrics_of(*internal[model][k])})
            for name, (positive, negative) in test_sets(info).items():
                index = np.r_[positive, negative]
                y = np.r_[np.ones(len(positive)), np.zeros(len(negative))]
                rows.append({"set": name, "model": model, "seed": seed, **metrics_of(y, matrix[k, index])})
    return pd.DataFrame(rows)


def per_family(external, info):
    """Recall por família no RanDS (média das seeds), só famílias com MIN_FAMILY amostras ou mais."""
    positive = test_sets(info)["rands"][0]
    families = info.family.to_numpy()[positive]
    table = {m: pd.Series((matrix[:, positive] >= 0.5).mean(0)).groupby(families).mean()
             for m, matrix in external.items()}
    table = pd.DataFrame(table)
    table.insert(0, "amostras", pd.Series(families).value_counts())
    return table[table.amostras >= MIN_FAMILY].sort_values("amostras", ascending=False)


def subsets(external, info):
    """Recall e especificidade (média das seeds) em recortes dos conjuntos externos."""
    masks = {
        "todos": np.ones(len(info), bool),
        "32_bits": ~info.is_64_bit.to_numpy(bool),
        "64_bits": info.is_64_bit.to_numpy(bool),
        "com_upx": info.upx.to_numpy(bool),
        "sem_upx": ~info.upx.to_numpy(bool),
        "sem_quase_duplicatas": info.near_distance.to_numpy() > NEAR_DUPLICATE,
    }
    rows = []
    for set_name, (positive, negative) in test_sets(info).items():
        for subset, mask in masks.items():
            p, n = positive[mask[positive]], negative[mask[negative]]
            for model, matrix in external.items():
                rows.append({"set": set_name, "subset": subset, "model": model,
                             "ransomwares": len(p), "legitimos": len(n),
                             "recall": (matrix[:, p] >= 0.5).mean() if len(p) else np.nan,
                             "specificity": (matrix[:, n] < 0.5).mean() if len(n) else np.nan})
    return pd.DataFrame(rows)


def bootstrap(external, info):
    """Intervalos de 95% da acurácia balanceada, por modelo e para as diferenças pareadas."""
    models = list(external)
    rng = np.random.default_rng(0)
    rows = []
    for set_name, (positive, negative) in test_sets(info).items():
        detected = np.stack([(external[m][:, positive] >= 0.5).mean(0) for m in models])
        correct = np.stack([(external[m][:, negative] < 0.5).mean(0) for m in models])
        families = info.family.to_numpy()[positive]
        if set_name == "outras_fontes":  # sem rótulo de família: cada amostra é um grupo
            families = np.arange(len(positive))
        _, groups = np.unique(families, return_inverse=True)
        n_groups = groups.max() + 1
        sums = np.stack([np.bincount(groups, weights=d, minlength=n_groups) for d in detected])
        sizes = np.bincount(groups, minlength=n_groups)
        draws = np.empty((N_BOOTSTRAP, len(models)))
        for b in range(N_BOOTSTRAP):
            g = np.bincount(rng.integers(0, n_groups, n_groups), minlength=n_groups)
            w = np.bincount(rng.integers(0, len(negative), len(negative)), minlength=len(negative))
            draws[b] = (sums @ g / (sizes @ g) + correct @ w / w.sum()) / 2
        draws = pd.DataFrame(draws, columns=models)
        observed = pd.Series((detected.mean(1) + correct.mean(1)) / 2, index=models)
        items = {m: (observed[m], draws[m]) for m in models}
        items |= {f"{a} - {b}": (observed[a] - observed[b], draws[a] - draws[b]) for a, b in COMPARISONS}
        for item, (value, series) in items.items():
            low, high = np.percentile(series, [2.5, 97.5])
            rows.append({"set": set_name, "item": item, "value": value, "ci_low": low, "ci_high": high})
    return pd.DataFrame(rows)


def other_malware(external, info):
    """A22: o que os modelos fazem com malwares que não são ransomware (todos do RanDS)."""
    types = pd.read_csv(EXPERIMENT_DIR / "analises" / "familias_outros_malwares.csv")
    types = types[types.usar == "sim"].assign(family=lambda t: t.familia.str.lower().replace({"njrat": "bladabindi"}))
    types = types.drop_duplicates("family").set_index("family").tipo
    others = np.flatnonzero((info.label == 2) & info.family.isin(types.index))
    ransomware, goodware = test_sets(info)["rands"]
    family = info.family.to_numpy()[others]
    kind = types.loc[family].to_numpy()
    rows, by_family, by_type = [], {}, {}
    for model, matrix in external.items():
        detected = (matrix[:, others] >= 0.5).mean(0)
        y = np.r_[np.ones(len(ransomware)), np.zeros(len(others))]
        separation = np.mean([roc_auc_score(y, np.r_[s[ransomware], s[others]]) for s in matrix])
        families = pd.Series(detected).groupby(family).agg(["mean", "size"])
        rows.append({"model": model,
                     "detecta_ransomware": (matrix[:, ransomware] >= 0.5).mean(),
                     "detecta_outro_malware": detected.mean(),
                     "detecta_outro_malware_macro": families[families["size"] >= MIN_FAMILY]["mean"].mean(),
                     "acusa_programa_legitimo": (matrix[:, goodware] >= 0.5).mean(),
                     "auc_ransomware_x_outro_malware": separation})
        by_family[model] = families["mean"]
        by_type[model] = pd.Series(detected).groupby(kind).mean()
    by_family = pd.DataFrame(by_family)
    by_family.insert(0, "amostras", pd.Series(family).value_counts())
    by_family.insert(0, "tipo", types.loc[by_family.index])
    by_type = pd.DataFrame(by_type)
    by_type.insert(0, "amostras", pd.Series(kind).value_counts())
    return pd.DataFrame(rows), by_family.reset_index(names="familia"), by_type.reset_index(names="tipo")


def near_distance(features, x_ext, device):
    """Para cada amostra externa, em quantos bytes ela difere da mais parecida do dataset original."""
    cache = PROCESSED_DIR / "externos_distancia.npy"
    if cache.exists() and len(np.load(cache, mmap_mode="r")) == len(x_ext):
        return np.load(cache)
    reference = torch.tensor(features, device=device)
    result = []
    for i in range(0, len(x_ext), 64):
        batch = torch.tensor(x_ext[i:i + 64], device=device)
        result.append((batch[:, None, :] != reference[None, :, :]).sum(2).amin(1).cpu().numpy())
    result = np.concatenate(result)
    np.save(cache, result)
    return result


def analyze(seeds, features, labels, x_ext, info, device):
    external, internal = load_predictions(seeds, labels, info)
    info = info.assign(near_distance=near_distance(features, x_ext, device))
    scores = per_seed_metrics(external, internal, info, seeds)
    summary = scores.groupby(["set", "model"])[METRICS].agg(["mean", "std"])
    summary.columns = [f"{m}_{s}" for m, s in summary.columns]
    families = per_family(external, info)
    macro = families.drop(columns="amostras").mean().rename("recall_macro_familias")
    comparison, malware_family, malware_type = other_malware(external, info)
    outputs = {
        "metricas_por_seed": scores,
        "resumo": summary.reset_index(),
        "recall_por_familia": families.reset_index(names="familia"),
        "recall_macro": macro.rename_axis("model").reset_index(),
        "recortes": subsets(external, info),
        "intervalos_bootstrap": bootstrap(external, info),
        "a22_comparacao": comparison,
        "a22_por_familia": malware_family,
        "a22_por_tipo": malware_type,
    }
    suffix = "" if len(seeds) == len(SEEDS) else f"_{len(seeds)}seeds"
    directory = OUTPUT_DIR / f"tabelas{suffix}"
    directory.mkdir(parents=True, exist_ok=True)
    for name, table in outputs.items():
        table.to_csv(directory / f"{name}.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 30, "display.max_rows", 100):
        for column in ["balanced_accuracy", "recall", "specificity", "auc"]:
            print(f"\n== {column} (média das seeds)")
            print(scores.pivot_table(index="model", columns="set", values=column).round(3))
        print("\n== recall macro por família (RanDS)\n", macro.round(3).to_string())
        print("\n== A22\n", comparison.round(3).to_string(index=False))
    print(f"\nTabelas em {directory}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, nargs="+", default=SEEDS)
    parser.add_argument("--resumo", action="store_true")
    args = parser.parse_args()
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    features, labels, x_ext, info, inputs = prepare()
    (OUTPUT_DIR / "parciais").mkdir(parents=True, exist_ok=True)
    WEIGHTS_DIR.mkdir(parents=True, exist_ok=True)
    if not args.resumo:
        for seed in args.seeds:
            run_seed(seed, features, labels, x_ext, inputs, device)
            print(f"seed {seed} concluída", flush=True)
    names = FORESTS + [n.upper() for n in NETWORKS]
    complete = [s for s in args.seeds
                if all((OUTPUT_DIR / "parciais" / f"{s}_{n}.npy").exists() for n in names)]
    analyze(complete, features, labels, x_ext, info, device)


if __name__ == "__main__":
    main()
