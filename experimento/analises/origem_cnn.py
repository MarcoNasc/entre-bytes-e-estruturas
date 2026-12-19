"""A CNN também depende de já conhecer a origem dos programas legítimos? (A55). Ver ../DECISOES.md (A55).

A A49 (dataset original) e a A50 (RanDS) separaram a origem dos programas legítimos (versão do linker) entre treino e teste
em árvores, RNN, LSTM e GRU. Nenhuma CNN passou por esse teste, embora a CNN do grupo tenha a maior média entre as redes
sobre bytes.

Feita em 17/12/2026, DEPOIS de conhecidas A49 e A50: é uma extensão para o site e não está na monografia.

Definido ANTES de rodar:
  Parte 1  dataset original. As mesmas 25 rodadas e os mesmos dois protocolos da A49 (origem e controle, mesmas partes).
           Modelos: XCEPTION (CNN do grupo) e CNN_PEQUENA, bytes crus, receita da A21 (Adamax, sem clipping)
  Parte 2  RanDS. As mesmas 25 rodadas da A50, origem pelo linker, origem e controle. Só a CNN_PEQUENA: a Xception levaria
           dias com cerca de 28 mil arquivos de treino por rodada
  comparações   origem - controle, acurácia balanceada e AUC, t pareado corrigido (0,20/0,60), Holm em cada parte (4
                hipóteses na parte 1; 2 na parte 2). As médias de RNN, GRU e Random Forests ao lado são as da A49 e da A50
  previsão      parte 1: queda parecida com a dos outros modelos sobre bytes, perto de 30 pontos de acurácia balanceada;
                parte 2: queda menor, de 0 a 10 pontos, sem significância, como na RNN e na GRU
  leitura       se a CNN cair bem menos que os demais na parte 1, a dependência da origem não é geral entre os modelos

Uso (a partir de experimento/, ambiente torch, GPU):
    python analises/origem_cnn.py            # roda o que falta e resume
    python analises/origem_cnn.py --teste    # 1 rodada de cada parte, 1 época, em parciais_teste/; só confere o código
    python analises/origem_cnn.py --resumo   # só resume
"""

import argparse
import gc
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from torch.utils.data import DataLoader, TensorDataset

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises import origem_rands as a50  # noqa: E402
from analises.divisao_por_familia import N_FOLDS, SEEDS, load_families  # noqa: E402
from analises.origem_legitimos import assign_origin_folds  # noqa: E402
from analises.teste_estatistico import corrected_paired_test, holm  # noqa: E402
from analises.testes_externos import decode_fields_padded  # noqa: E402
from analises.treino_ampliado_resumo import metrics  # noqa: E402
from analises.vieses_redes import BATCH_SIZE, DATA_PATH, MODEL_CONFIG, TRAIN_CONFIG  # noqa: E402
from main import set_seed  # noqa: E402
from src.cnn import XceptionColSeq  # noqa: E402
from src.dataset import DatasetSplit, load_csv_dataset, make_dataloaders, to_model_tensor  # noqa: E402
from src.evaluate import predict_probabilities  # noqa: E402
from src.models import build_model  # noqa: E402
from src.train import train_model  # noqa: E402

RESULTS = EXPERIMENT_DIR / "results" / "analises"
OUTPUT_DIR = RESULTS / "origem_cnn"
PROTOCOLS = ["controle", "origem"]
PARTS = {"original": ["CNN_PEQUENA", "XCEPTION"], "rands": ["CNN_PEQUENA"]}
SAVED = {"original": ("origem_legitimos", "{protocol}_{seed}_{k}"), "rands": ("origem_rands", "redes_linker_{protocol}_{seed}_{k}")}
REFERENCES = ["RNN", "LSTM", "GRU", "RF_BYTES", "RF_ALINHADO", "RF_CAMPOS", "RF_CAMPOS_SO", "XGB_CAMPOS"]


def fit_cnn(name, x, y, tr, va, te, seed, device, train_config):
    """A receita das CNNs em testes_externos.run_seed (A21)."""
    representation = MODEL_CONFIG["representation"]
    loaders = make_dataloaders(DatasetSplit(x[tr], y[tr], x[va], y[va], x[va], y[va]), BATCH_SIZE, representation, 1024, seed)
    set_seed(seed)
    model = XceptionColSeq() if name == "XCEPTION" else build_model("cnn_pequena", **MODEL_CONFIG)
    train_model(model, loaders[0], loaders[1], device=device, verbose=False,
                **{**train_config, "optimizer_name": "adamax", "max_grad_norm": 0})
    data = TensorDataset(to_model_tensor(x[te], representation, 1024), torch.zeros(len(te)))
    model.zero_grad(set_to_none=True)  # solta a memória do treino antes de prever (ver alinhamento_redes.py)
    del loaders
    gc.collect()
    torch.cuda.empty_cache()
    p = predict_probabilities(model, DataLoader(data, batch_size=128), device)[1]
    assert np.isfinite(p).all(), f"previsões inválidas em {name}, seed {seed}"
    torch.cuda.empty_cache()
    return p.astype(np.float32)


def load_original():
    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    return features, labels, load_families(features, labels), decode_fields_padded(features).linker.to_numpy()


def original_rounds(data, seed):
    """{(protocolo, parte): (treino, validação, teste)}, como em origem_legitimos.part_one."""
    _, labels, families, linker = data
    result = {}
    for protocol, folds in assign_origin_folds(labels, families, linker, seed).items():
        for k in range(N_FOLDS):
            te, va = np.flatnonzero(folds == k), np.flatnonzero(folds == (k + 1) % N_FOLDS)
            result[protocol, k] = (np.flatnonzero((folds != k) & (folds != (k + 1) % N_FOLDS)), va, te)
    return result


def run(part, data, device, test):
    x, y = (data[0], data[1]) if part == "original" else (data["x"], data["y"])
    train_config = dict(TRAIN_CONFIG, epochs=1) if test else TRAIN_CONFIG
    folder = OUTPUT_DIR / ("parciais_teste" if test else "parciais")
    folder.mkdir(parents=True, exist_ok=True)
    for name in PARTS[part]:
        for seed in SEEDS[:1] if test else SEEDS:
            by_round = original_rounds(data, seed) if part == "original" else {
                (protocol, k): parts[protocol] for k in range(N_FOLDS) for parts in [a50.rounds(data, "linker", seed, k)]
                for protocol in PROTOCOLS}
            for (protocol, k), (tr, va, te) in by_round.items():
                path = folder / f"{part}_{name}_{protocol}_{seed}_{k}.npz"
                if path.exists() or (test and k > 0):
                    continue
                directory, pattern = SAVED[part]
                saved = np.load(RESULTS / directory / "parciais" / (pattern.format(protocol=protocol, seed=seed, k=k) + ".npz"))
                assert np.array_equal(saved["te"], te), f"partes diferentes das já rodadas: {path.stem}"
                start = time.perf_counter()
                a50.save(path, {"te": te, "p": fit_cnn(name, x, y, tr, va, te, seed, device, train_config)})
                print(f"{path.stem}: {time.perf_counter() - start:.0f} s", flush=True)


def summarize(labels):
    rows, tests = [], []
    for part, models in PARTS.items():
        for m in models:
            for protocol in PROTOCOLS:
                for seed in SEEDS:
                    for k in range(N_FOLDS):
                        d = np.load(OUTPUT_DIR / "parciais" / f"{part}_{m}_{protocol}_{seed}_{k}.npz")
                        rows.append({"base": part, "model": m, "protocol": protocol, "round": f"{seed}-{k}",
                                     **metrics(labels[part][d["te"]], d["p"])})
    new = pd.DataFrame(rows)
    old = pd.read_csv(RESULTS / "origem_legitimos" / "metricas_por_rodada.csv").assign(base="original")
    old_rands = pd.read_csv(RESULTS / "origem_rands" / "metricas_por_rodada.csv").assign(base="rands")
    if "proxy" in old_rands:
        old_rands = old_rands[old_rands.proxy == "linker"]
    old = pd.concat([old, old_rands])
    old = old[old.model.isin(REFERENCES) & old.protocol.isin(PROTOCOLS)]
    values = ["balanced_accuracy", "recall", "specificity", "auc"]
    table = pd.concat([old[["base", "model", "protocol", "round", *values]], new[["base", "model", "protocol", "round", *values]]])
    counts = table.groupby(["base", "model", "protocol"])["round"].agg(["size", "nunique"])
    assert (counts == 25).all().all(), counts
    summary = table.groupby(["base", "model", "protocol"])[values].mean()
    for part, models in PARTS.items():
        block = []
        for metric in ("balanced_accuracy", "auc"):
            wide = new[new.base == part].pivot(index="round", columns=["protocol", "model"], values=metric)
            for m in models:
                t = corrected_paired_test((wide["origem"][m] - wide["controle"][m]).to_numpy(), 0.20 / 0.60)
                block.append({"base": part, "model": m, "metric": metric, "diferenca": t["mean_difference"],
                              "ic95_low": t["ci_low"], "ic95_high": t["ci_high"], "p": t["p_corrected"]})
        block = pd.DataFrame(block)
        block["p_holm"] = holm(block.p)
        tests.append(block)
    tests = pd.concat(tests)
    new.to_csv(OUTPUT_DIR / "metricas_por_rodada.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "resumo.csv")
    tests.to_csv(OUTPUT_DIR / "comparacoes.csv", index=False)
    with pd.option_context("display.width", 220, "display.max_rows", 100):
        print("\nMédia das 25 rodadas\n", summary.unstack("protocol").round(3))
        print("\nOrigem - controle\n", tests.round(4).to_string(index=False))
    print(f"\nSaídas em {OUTPUT_DIR}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--teste", action="store_true")
    parser.add_argument("--resumo", action="store_true")
    args = parser.parse_args()
    original, rands = load_original(), a50.load()
    if not args.resumo:
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        print(f"dispositivo: {device}", flush=True)
        run("original", original, device, args.teste)
        run("rands", rands, device, args.teste)
    if not args.teste:
        summarize({"original": original[1], "rands": rands["y"]})


if __name__ == "__main__":
    main()
