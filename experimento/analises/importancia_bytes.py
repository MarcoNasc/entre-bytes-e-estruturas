"""Em que partes do cabeçalho os modelos se apoiam? (P6). Ver ../DECISOES.md (seção A12).

Duas medidas, definidas ANTES de rodar, nas 20 divisões de A6 (seeds 42 a 61):
  impureza     importância de cada um dos 1.024 bytes no Random Forest (feature_importances_, calculada
               no treino). Só existe para o Random Forest e tende a favorecer bytes com muitos valores.
  permutação   para cada bloco de 16 bytes, embaralha o bloco entre as amostras do TESTE, com o modelo já
               treinado, e mede quanto a AUC e a acurácia balanceada caem (média de 10 sorteios).
               Vale para Random Forest, RNN e GRU; o bloco é o passo recorrente das redes (D3).

Cada posição é traduzida para o campo do PE que a ocupa em cada arquivo (src/pe_fields.py), porque
o início do cabeçalho PE varia e a mesma posição pode guardar campos diferentes.

Também mede, por permutação de um campo por vez, o Random Forest com os 41 campos de A11.

Como ler: queda pequena não quer dizer informação inútil. Blocos e campos são redundantes entre si,
e o modelo pode tirar de um o que perdeu no outro.

As redes são treinadas como em main.py (RNN, LSTM e GRU em sequência, com os mesmos lotes), e o script
confere se elas repetem as métricas de A6. As previsões ficam salvas e alimentam as figuras (P5).

Uso (a partir de experimento/, ambiente torch, depois de comparacao_modelos.py):
    python analises/importancia_bytes.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import balanced_accuracy_score, roc_auc_score

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.comparacao_modelos import load_main_protocol  # noqa: E402
from analises.teste_estatistico import SEEDS  # noqa: E402
from analises.vieses_redes import BATCH_SIZE, DATA_PATH, MODEL_CONFIG, TRAIN_CONFIG  # noqa: E402
from main import set_seed  # noqa: E402
from src.baselines import build_baselines  # noqa: E402
from src.dataset import DatasetSplit, load_csv_dataset, make_dataloaders, split_dataset  # noqa: E402
from src.evaluate import compute_metrics  # noqa: E402
from src.models import build_model  # noqa: E402
from src.pe_fields import REGIONS, byte_map, decode_fields  # noqa: E402
from src.train import train_model  # noqa: E402

OUTPUT_DIR = EXPERIMENT_DIR / "results" / "analises" / "importancia_bytes"
NETWORKS = ["rnn", "lstm", "gru"]
PERMUTED = ["RANDOM_FOREST", "RNN", "GRU"]
BLOCK, N_BLOCKS, N_REPEATS = 16, 64, 10


def network_predictor(model, device):
    model.eval()

    @torch.no_grad()
    def predict(x):
        parts = [model(torch.as_tensor(x[i:i + 2048].astype(np.int64), device=device)).float().cpu().numpy()
                 for i in range(0, len(x), 2048)]
        return 1 / (1 + np.exp(-np.concatenate(parts)))
    return predict


def permutation_drops(predict, x, y, groups, rng):
    """Queda de AUC e de acurácia balanceada ao embaralhar cada grupo de colunas entre as amostras."""
    reference = predict(x)
    auc, balanced = roc_auc_score(y, reference), balanced_accuracy_score(y, reference >= 0.5)
    rows = []
    for g, columns in enumerate(groups):
        batch = np.repeat(x[None], N_REPEATS, axis=0)
        for repeat in batch:
            repeat[:, columns] = x[rng.permutation(len(x))][:, columns]
        p = predict(batch.reshape(-1, x.shape[1])).reshape(N_REPEATS, -1)
        rows.append({"group": g,
                     "auc_drop": auc - np.mean([roc_auc_score(y, q) for q in p]),
                     "balanced_accuracy_drop": balanced - np.mean([balanced_accuracy_score(y, q >= 0.5) for q in p])})
    return pd.DataFrame(rows)


def run(features, labels, fields, device):
    index = np.arange(len(labels)).reshape(-1, 1)
    blocks = [list(range(i * BLOCK, (i + 1) * BLOCK)) for i in range(N_BLOCKS)]
    predictions, impurity, drops, field_drops = [], [], [], []
    for seed in SEEDS:
        split = split_dataset(index, labels, random_state=seed)
        tr, va, te = split.x_train[:, 0], split.x_val[:, 0], split.x_test[:, 0]
        x, y = features[te], labels[te]
        predictors = {}

        for name in ("LOGREG", "RANDOM_FOREST"):
            model = build_baselines(seed)[name].fit(features[tr].astype(float), labels[tr])
            predictors[name] = lambda z, m=model: m.predict_proba(z.astype(float))[:, 1]
            if name == "RANDOM_FOREST":
                impurity.append(pd.Series(model.feature_importances_, name=seed))

        # Um gerador de lotes para as três redes, na ordem de main.py: só assim A6 se repete.
        loaders = make_dataloaders(
            DatasetSplit(features[tr], labels[tr], features[va], labels[va], x, y),
            BATCH_SIZE, MODEL_CONFIG["representation"], 1024, seed)
        for name in NETWORKS:
            set_seed(seed)
            model = build_model(name, **MODEL_CONFIG)
            train_model(model, loaders[0], loaders[1], device=device, verbose=False, **TRAIN_CONFIG)
            predictors[name.upper()] = network_predictor(model, device)

        for name, predict in predictors.items():
            predictions.append(pd.DataFrame({"seed": seed, "model": name, "sample": te, "label": y,
                                             "probability": predict(x)}))
        for name in PERMUTED:
            rng = np.random.default_rng(seed)  # os mesmos sorteios para os três modelos
            drops.append(permutation_drops(predictors[name], x, y, blocks, rng).assign(model=name, seed=seed))

        forest = build_baselines(seed)["RANDOM_FOREST"].fit(fields.to_numpy()[tr], labels[tr])
        rng = np.random.default_rng(seed)
        field_drops.append(permutation_drops(
            lambda z, m=forest: m.predict_proba(z)[:, 1], fields.to_numpy()[te], y,
            [[i] for i in range(fields.shape[1])], rng,
        ).assign(impurity=forest.feature_importances_, seed=seed))
        print(f"seed {seed} concluída", flush=True)
    return (pd.concat(predictions, ignore_index=True), pd.concat(impurity, axis=1),
            pd.concat(drops, ignore_index=True), pd.concat(field_drops, ignore_index=True))


def check_against_main_protocol(predictions):
    """As previsões salvas devem dar as mesmas métricas de A6."""
    reference = load_main_protocol().set_index(["model", "round"])
    rows = []
    for (model, seed), g in predictions.groupby(["model", "seed"]):
        m, r = compute_metrics(g.label, g.probability), reference.loc[(model, seed)]
        rows.append({"model": model, "max_difference": max(abs(m[k] - r[k]) for k in ("balanced_accuracy", "auc"))})
    return pd.DataFrame(rows).groupby("model").max()


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    fields = decode_fields(features)

    # Região e campo de cada posição em cada arquivo.
    maps = [byte_map(b) for b in features]
    region = np.stack([m[0] for m in maps])
    names = np.stack([m[1] for m in maps])
    share = np.stack([(region == r).mean(0) for r in range(len(REGIONS))])  # (região, posição)

    predictions, impurity, drops, field_drops = run(features, labels, fields, device)
    differences = check_against_main_protocol(predictions)

    positions = pd.DataFrame({"position": range(1024), "importance": impurity.mean(axis=1), "importance_std": impurity.std(axis=1)})
    top_names = [pd.Series(names[:, j]).value_counts(normalize=True) for j in range(1024)]
    positions["most_common_field"] = [t.index[0] for t in top_names]
    positions["field_share"] = [t.iloc[0] for t in top_names]
    positions["most_common_region"] = [REGIONS[r] for r in share.argmax(0)]
    for r, name in enumerate(REGIONS):
        positions[f"share: {name}"] = share[r]

    # Importância de cada região: a de cada posição é repartida conforme os arquivos em que ela cai na região.
    regions = pd.DataFrame({"region": REGIONS, "importance": share @ positions.importance.to_numpy(),
                            "bytes_share": share.mean(1)})
    regions["importance_per_byte_ratio"] = regions.importance / regions.bytes_share

    blocks = drops.groupby(["model", "group"])[["auc_drop", "balanced_accuracy_drop"]].agg(["mean", "std"])
    blocks.columns = ["_".join(c) for c in blocks.columns]
    blocks = blocks.reset_index().rename(columns={"group": "block"})
    block_share = share.reshape(len(REGIONS), N_BLOCKS, BLOCK).mean(2)
    blocks["first_byte"] = blocks.block * BLOCK
    blocks["most_common_region"] = [REGIONS[r] for r in block_share.argmax(0)[blocks.block]]

    per_field = field_drops.groupby("group")[["auc_drop", "balanced_accuracy_drop", "impurity"]].mean()
    per_field.insert(0, "field", fields.columns)

    predictions.to_csv(OUTPUT_DIR / "previsoes.csv", index=False)
    positions.to_csv(OUTPUT_DIR / "impureza_por_posicao.csv", index=False)
    regions.to_csv(OUTPUT_DIR / "impureza_por_regiao.csv", index=False)
    drops.to_csv(OUTPUT_DIR / "permutacao_por_seed.csv", index=False)
    blocks.to_csv(OUTPUT_DIR / "permutacao_por_bloco.csv", index=False)
    per_field.to_csv(OUTPUT_DIR / "campos.csv", index=False)

    pair = blocks.pivot(index="block", columns="model", values="auc_drop_mean")
    with pd.option_context("display.width", 250, "display.max_columns", 30, "display.max_rows", 200):
        print("\nMaior diferença em relação às métricas de A6:\n", differences)
        print("\n20 bytes mais importantes (impureza):\n",
              positions.sort_values("importance", ascending=False).iloc[:20, :6].round(4).to_string(index=False))
        print("\nPor região:\n", regions.round(3).to_string(index=False))
        for model, g in blocks.groupby("model"):
            print(f"\n{model}: 8 blocos com maior queda de AUC\n",
                  g.sort_values("auc_drop_mean", ascending=False).head(8).round(4).to_string(index=False))
            print("soma das quedas de AUC:", round(g.auc_drop_mean.sum(), 3))
        print("\nCorrelação de Spearman entre os modelos (queda de AUC por bloco):\n", pair.corr("spearman").round(2))
        print("\nCampos (Random Forest de A11):\n",
              per_field.sort_values("auc_drop", ascending=False).head(15).round(4).to_string(index=False))


if __name__ == "__main__":
    main()
