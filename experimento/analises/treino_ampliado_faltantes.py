"""Treinar com o RanDS os modelos que a A24 deixou de fora (A45). Ver ../DECISOES.md (A45).

A A24 retreinou 19 modelos com o dataset original mais o RanDS. Ficaram de fora os modelos de boosting e os
vizinhos mais próximos (A33), os algoritmos e a MLP sobre campos (A35, A40), os bytes alinhados (A39, A43) e as
redes recorrentes sobre campos (A44). Pergunta: as conclusões sobre representação e sobre a recorrência se
mantêm quando o treino tem 34 mil arquivos? Os modelos de fundação (TabPFN e TabICL) ficam de fora: o contexto
deles não comporta esse treino.

Definido ANTES de rodar (protocolo da A24, sem mudar nada):
  treino       "antes" = só o dataset original (70%); "depois" = original + RanDS (33.922 arquivos), com a mesma
               divisão 70/15/15 de cada base e os mesmos arquivos de teste da A24. O MarauderMap, o Goodware
               Dataset e o conjunto de 2024 nunca entram em treino nem em validação. Seeds 42 a 44.
  testes       original (15%), RanDS (15%), MarauderMap + Goodware e 2024; mesmas métricas da A24
  modelos      sobre os 1.024 bytes   XGBoost, HistGradientBoosting, 1 e 5 vizinhos (Hamming)
               sobre os 41 campos     XGBoost, HistGradientBoosting, regressão logística, 1 e 5 vizinhos,
                                      MLP (com e sem os seis campos de origem)
               sobre bytes alinhados  Random Forest e XGBoost (ALINHADO e SO_PE), Random Forest com campos +
                                      alinhado, RNN e GRU (ALINHADO e SO_PE)
               sobre campos, 1 por    RNN e GRU, com a ordem real e embaralhada (FieldSequenceClassifier)
               passo
               Os hiperparâmetros são os das análises originais (padrão, ou a grade da A40 escolhida na validação
               para a MLP); nada é reajustado para o treino maior.
  vizinhos     calculados na GPU, por distância de Hamming; os empates ficam com o primeiro vizinho encontrado
               (o sklearn também desempata de forma arbitrária)
  leitura      a A24 mostrou ganho grande das redes e pequeno do Random Forest com campos. Se o ganho dos modelos
               aqui for parecido, a conclusão "mais dados ajudam, mas a representação continua pesando" vale
               para todos os modelos; se a ordem dos campos passar a importar com mais dados, a conclusão da A44
               muda.

Uso (a partir de experimento/, ambiente torch):
    python analises/treino_ampliado_faltantes.py --plano    lista o que será treinado
    python analises/treino_ampliado_faltantes.py --teste    1 seed, treino reduzido, 1 época; confere o código
    python analises/treino_ampliado_faltantes.py            treina o que falta (retoma de onde parou)
    python analises/treino_ampliado_faltantes.py --resumo   monta as tabelas (não treina)
"""

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import QuantileTransformer, StandardScaler
from xgboost import XGBClassifier

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.alinhamento_pe import align  # noqa: E402
from analises.mlp_campos import tune  # noqa: E402
from analises.recorrentes_alinhadas import fit_predict as fit_aligned_network  # noqa: E402
from analises.recorrentes_campos import fit_predict as fit_field_network  # noqa: E402
from analises.treino_ampliado import SEEDS, indices, load_pool, plan, split_indices  # noqa: E402
from analises.treino_ampliado_resumo import N_BOOTSTRAP, load as load_reference, metrics, near_rands  # noqa: E402
from analises.vieses_redes import TRAIN_CONFIG  # noqa: E402
from src.baselines import build_baselines  # noqa: E402

OUTPUT_DIR = EXPERIMENT_DIR / "results" / "analises" / "treino_ampliado_faltantes"
# nome -> (tipo, representação, argumento)
MODELS = {
    "XGB_BYTES": ("xgb", "BYTES", None), "HGB_BYTES": ("hgb", "BYTES", None), "KNN_BYTES": ("knn", "BYTES", None),
    "XGB_CAMPOS": ("xgb", "CAMPOS", None), "HGB_CAMPOS": ("hgb", "CAMPOS", None),
    "LOGREG_CAMPOS": ("logreg", "CAMPOS", None), "KNN_CAMPOS": ("knn", "CAMPOS", None),
    "MLP_CAMPOS": ("mlp", "CAMPOS", None), "MLP_CAMPOS_SO": ("mlp", "CAMPOS_SO", None),
    "RF_ALINHADO": ("rf", "ALINHADO", None), "XGB_ALINHADO": ("xgb", "ALINHADO", None),
    "RF_SO_PE": ("rf", "SO_PE", None), "XGB_SO_PE": ("xgb", "SO_PE", None),
    "RF_CAMPOS_ALINHADO": ("rf", "CAMPOS_ALINHADO", None),
    "RNN_ALINHADO": ("net_bytes", "ALINHADO", "rnn"), "GRU_ALINHADO": ("net_bytes", "ALINHADO", "gru"),
    "RNN_SO_PE": ("net_bytes", "SO_PE", "rnn"), "GRU_SO_PE": ("net_bytes", "SO_PE", "gru"),
    "RNN_SEQ_CAMPOS": ("net_fields", "CAMPOS", ("rnn", False)), "GRU_SEQ_CAMPOS": ("net_fields", "CAMPOS", ("gru", False)),
    "RNN_SEQ_EMBARALHADO": ("net_fields", "CAMPOS", ("rnn", True)),
    "GRU_SEQ_EMBARALHADO": ("net_fields", "CAMPOS", ("gru", True)),
}
OUTPUTS = {name: ([name.replace("KNN", "KNN1"), name.replace("KNN", "KNN5")] if kind == "knn" else [name])
           for name, (kind, _, _) in MODELS.items()}
REFERENCES = ["RANDOM_FOREST", "CAMPOS", "GRU", "RNN"]  # da A24, só para comparar nas mesmas tabelas
TEST_TRAIN, TEST_VAL = 3000, 1000


def output_path(phase, seed, model, test=False):
    return OUTPUT_DIR / ("parciais_teste" if test else "parciais") / f"{phase}_{seed}_{model}.npy"


def save(path, probabilities):
    if not np.isfinite(probabilities).all():
        raise FloatingPointError(f"previsões inválidas em {path.name}")
    temporary = path.with_name(path.stem + ".tmp.npy")
    np.save(temporary, probabilities.astype(np.float32))
    temporary.replace(path)


def knn_scores(x_train, y_train, x_eval, device, batch=48, chunk=6000):
    """Previsão de 1 e 5 vizinhos pela distância de Hamming (posições diferentes), na GPU."""
    reference = torch.as_tensor(np.ascontiguousarray(x_train), device=device)
    labels = torch.as_tensor(y_train, device=device).float()
    one, five = np.empty(len(x_eval), np.float32), np.empty(len(x_eval), np.float32)
    for i in range(0, len(x_eval), batch):
        block = torch.as_tensor(np.ascontiguousarray(x_eval[i:i + batch]), device=device)
        best_distance = torch.full((len(block), 5), 1e9, device=device)
        best_label = torch.zeros((len(block), 5), device=device)
        for j in range(0, len(reference), chunk):
            distance = (block[:, None, :] != reference[None, j:j + chunk]).sum(2).float()
            k = min(5, distance.shape[1])
            near, where = torch.topk(distance, k, dim=1, largest=False)
            candidates = torch.cat([best_distance, near], 1)
            candidate_labels = torch.cat([best_label, labels[j:j + chunk][where]], 1)
            best_distance, order = torch.topk(candidates, 5, dim=1, largest=False)
            best_label = torch.gather(candidate_labels, 1, order)
        one[i:i + batch] = best_label[:, 0].cpu().numpy()
        five[i:i + batch] = best_label.mean(1).cpu().numpy()
    return one, five


def predict_in_chunks(model, x):
    return np.concatenate([model.predict_proba(x[i:i + 20000].astype(np.float32))[:, 1]
                           for i in range(0, len(x), 20000)])


def fit_one(name, matrices, labels, train, val, seed, device, train_config):
    """Probabilidades de ransomware para TODAS as amostras do conjunto geral (dict saída -> vetor)."""
    kind, representation, argument = MODELS[name]
    x, y = matrices[representation], labels
    if kind == "knn":
        one, five = knn_scores(x[train], y[train], x, device)
        return {name.replace("KNN", "KNN1"): one, name.replace("KNN", "KNN5"): five}
    if kind in ("xgb", "hgb", "rf", "logreg"):
        if kind == "xgb":
            model = XGBClassifier(random_state=seed, n_jobs=-1, tree_method="hist")
        elif kind == "hgb":
            model = HistGradientBoostingClassifier(random_state=seed)
        elif kind == "rf":
            model = build_baselines(seed)["RANDOM_FOREST"]
        else:
            model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=5000))
        model.fit(x[train].astype(np.float32), y[train])
        return {name: predict_in_chunks(model, x)}
    if kind == "mlp":
        model, _, _ = tune(x[train], y[train], x[val], y[val], seed)
        return {name: np.concatenate([model.predict_proba(x[i:i + 20000])[:, 1] for i in range(0, len(x), 20000)])}
    if kind == "net_bytes":
        x8 = x.astype(np.uint8)
        return {name: fit_aligned_network(argument, x8[train], y[train], x8[val], y[val], x8, seed, device,
                                          train_config)}
    cell, shuffled = argument  # net_fields
    scaler = QuantileTransformer(n_quantiles=min(1000, len(train)), output_distribution="normal", random_state=seed)
    scaled = scaler.fit(x[train]).transform(x)
    columns = np.random.default_rng(seed).permutation(x.shape[1]) if shuffled else np.arange(x.shape[1])
    scaled = scaled[:, columns]
    return {name: fit_field_network(cell, scaled[train], y[train], scaled[val], y[val], scaled, seed, device,
                                    train_config)}


def train(args):
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    features, meta, fields, keep = load_pool()
    runs, labels = plan(meta)
    aligned, only_pe = align(features)
    matrices = {"BYTES": features, "CAMPOS": fields, "CAMPOS_SO": fields[:, keep], "ALINHADO": aligned,
                "SO_PE": only_pe, "CAMPOS_ALINHADO": np.hstack([fields, aligned])}
    original = indices(meta, "original", 0, 1)
    seeds = SEEDS[:1] if args.teste else SEEDS
    train_config = dict(TRAIN_CONFIG, epochs=1) if args.teste else TRAIN_CONFIG
    (OUTPUT_DIR / ("parciais_teste" if args.teste else "parciais")).mkdir(parents=True, exist_ok=True)
    for seed in seeds:
        o_train, o_val, _ = split_indices(original, labels, seed)
        phases = {"antes": (o_train, o_val),
                  "depois": (runs["ampliado", seed]["train"], runs["ampliado", seed]["val"])}
        for phase, (tr, va) in phases.items():
            if args.teste:
                rng = np.random.default_rng(seed)
                tr, va = rng.choice(tr, min(TEST_TRAIN, len(tr)), replace=False), rng.choice(va, min(TEST_VAL, len(va)),
                                                                                              replace=False)
            for name in MODELS:
                paths = {out: output_path(phase, seed, out, args.teste) for out in OUTPUTS[name]}
                if all(p.exists() for p in paths.values()):
                    continue
                start = time.perf_counter()
                result = fit_one(name, matrices, labels, tr, va, seed, device, train_config)
                for out, probabilities in result.items():
                    save(paths[out], probabilities)
                print(f"{phase} {seed} {name}: {time.perf_counter() - start:.0f} s", flush=True)
                torch.cuda.empty_cache()
        print(f"== seed {seed} concluída", flush=True)
    print("== tudo concluído", flush=True)


def load_new(phase, seed, model):
    path = output_path(phase, seed, model)
    return np.load(path) if path.exists() else None


def summarize():
    features, meta, _, _ = load_pool()
    runs, labels = plan(meta)
    fixed = {"outras_fontes": np.r_[indices(meta, "maraudermap", 1), indices(meta, "goodware_ds", 0)],
             "2024": indices(meta, "2024", 0, 1)}
    near = near_rands(features, meta, np.r_[fixed["outras_fontes"], fixed["2024"]])
    outputs = [out for outs in OUTPUTS.values() for out in outs]
    rows, intervals = [], []
    for model in outputs + REFERENCES:
        reference = model in REFERENCES

        def get(phase, seed):
            if reference:
                return load_reference("antes" if phase == "antes" else "ampliado", seed, model)
            return load_new(phase, seed, model)

        seeds = [s for s in SEEDS if get("antes", s) is not None and get("depois", s) is not None]
        if not seeds:
            continue
        stored = {"antes": [], "depois": []}
        for phase in stored:
            for seed in seeds:
                p = get(phase, seed)
                tests = runs["ampliado", seed]["tests"]
                sets = {"original": tests["original"], "rands": tests["rands"], **fixed}
                sets |= {f"{n} sem quase-duplicatas": i[~near[i]] for n, i in fixed.items()}
                for name, i in sets.items():
                    rows.append({"model": model, "fase": phase, "set": name, "seed": seed, "amostras": len(i),
                                 **metrics(labels[i], p[i])})
                stored[phase].append(p)
        rng = np.random.default_rng(0)
        for name, i in fixed.items():
            correct = {ph: np.mean([(p[i] >= 0.5) == (labels[i] == 1) for p in v], axis=0) for ph, v in stored.items()}
            difference = correct["depois"] - correct["antes"]
            ransom, legit = difference[labels[i] == 1], difference[labels[i] == 0]
            draws = [(rng.choice(ransom, len(ransom)).mean() + rng.choice(legit, len(legit)).mean()) / 2
                     for _ in range(N_BOOTSTRAP)]
            low, high = np.percentile(draws, [2.5, 97.5])
            intervals.append({"model": model, "set": name, "diferenca": (ransom.mean() + legit.mean()) / 2,
                              "ic_baixo": low, "ic_alto": high, "seeds": len(seeds)})
    scores, intervals = pd.DataFrame(rows), pd.DataFrame(intervals)
    directory = OUTPUT_DIR / "tabelas"
    directory.mkdir(parents=True, exist_ok=True)
    scores.to_csv(directory / "por_seed.csv", index=False)
    intervals.to_csv(directory / "intervalos.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 30, "display.max_rows", 300):
        for column in ["balanced_accuracy", "recall", "specificity", "auc"]:
            print(f"\n== {column} (antes -> depois)")
            print(scores.pivot_table(index="model", columns=["set", "fase"], values=column).round(3))
        print("\n== diferença depois - antes (pontos, IC 95%)\n", intervals.round(3).to_string(index=False))
    print(f"\nTabelas em {directory}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--plano", action="store_true")
    parser.add_argument("--teste", action="store_true")
    parser.add_argument("--resumo", action="store_true")
    args = parser.parse_args()
    if args.plano:
        for name, (kind, representation, argument) in MODELS.items():
            print(f"{name:22s} {kind:10s} {representation:16s} -> {', '.join(OUTPUTS[name])}")
        print(f"{sum(len(o) for o in OUTPUTS.values())} saídas x 3 seeds x 2 fases")
        return
    if args.resumo:
        summarize()
    else:
        train(args)


if __name__ == "__main__":
    main()
