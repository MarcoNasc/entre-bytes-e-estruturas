"""O alinhamento ajuda as demais redes tanto quanto ajudou a RNN, a GRU e a CNN? (A52). Ver ../DECISOES.md (A52).

Os bytes alinhados (A39) só foram dados à RNN e à GRU (A43) e às CNNs 1D e 2D (A46). Faltavam as outras redes que leem
bytes. A CNN pequena (A16) não entra: é a mesma rede da CNN 2D da A46, que já tem bytes alinhados.

Feita em 17/12/2026, DEPOIS de conhecidos A39, A43, A46 e A47: é uma extensão para o site e não está na monografia.

Definido ANTES de rodar:
  entrada       ALINHADO, a da A39: área DOS completada com zeros até 512 bytes + 768 bytes a partir da assinatura PE
                (1.280 bytes, 80 passos de 16 bytes; na CNN do grupo, imagem de 40 x 32 bytes, 320 x 256 pixels)
  modelos       LSTM, BILSTM, BIGRU, IRNN, TRANSFORMER, CONV_RNN, CONV_LSTM, CONV_GRU e XCEPTION, com a configuração e a
                receita de treino da A21; nada é reajustado para o novo tamanho
                CNN+RNN, CNN+LSTM, CNN+GRU: média simples das probabilidades, como na A15; a RNN e a GRU alinhadas são as
                já salvas (A43 e, por família, A47)
  protocolos    os de sempre: seeds 42 a 61 na mesma coleta, 2024, RanDS e MarauderMap + Goodware; famílias nunca
                vistas com 5 repetições x 5 partes (A5)
  comparações   ALINHADO - BYTES nos 12 modelos, acurácia balanceada, Holm em cada um dos 5 testes. BYTES são as
                previsões e métricas já salvas (A5, A7, A9, A14, A15, A21). Mesma coleta e famílias: t de Nadeau e
                Bengio (0,15/0,70 e 0,20/0,60); conjuntos fixos: bootstrap em dois níveis da A37.
  previsão      ganhos pequenos, de 0 a 7 pontos, como na RNN, na GRU e nas CNNs, e menores no RanDS do que os do Random
                Forest (+13,5) e do XGBoost (+17,0).
  leitura       se alguma rede ganhar tanto quanto as árvores, "o alinhamento ajuda menos as redes" deixa de valer em geral.

Uso (a partir de experimento/, ambiente torch, GPU):
    python analises/alinhamento_redes.py            # roda o que falta e resume
    python analises/alinhamento_redes.py --teste    # 1 seed e 1 parte, 1 época, saída em parciais_teste/; confere o código
    python analises/alinhamento_redes.py --resumo   # só resume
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

from analises import combinacoes_cnn_rnn as a15  # noqa: E402
from analises.alinhamento_pe import align, balanced_accuracy  # noqa: E402
from analises.divisao_por_familia import N_FOLDS, assign_folds, load_families  # noqa: E402
from analises.divisao_por_familia import SEEDS as FAMILY_SEEDS  # noqa: E402
from analises.equivalencia import N_BOOTSTRAP, two_level  # noqa: E402
from analises.teste_estatistico import corrected_paired_test, holm  # noqa: E402
from analises.teste_externo_2024 import load_external as load_2024  # noqa: E402
from analises.testes_externos import load_external, test_sets  # noqa: E402
from analises.vieses_redes import BATCH_SIZE, DATA_PATH, MODEL_CONFIG, TRAIN_CONFIG  # noqa: E402
from main import set_seed  # noqa: E402
from src.cnn import IMAGE_SIDE, PIXELS_PER_BYTE, XceptionColSeq  # noqa: E402
from src.dataset import DatasetSplit, load_csv_dataset, make_dataloaders, split_dataset, to_model_tensor  # noqa: E402
from src.evaluate import predict_probabilities  # noqa: E402
from src.models import build_model  # noqa: E402
from src.train import train_model  # noqa: E402

RESULTS = EXPERIMENT_DIR / "results" / "analises"
OUTPUT_DIR = RESULTS / "alinhamento_redes"
SEEDS = list(range(42, 62))
LENGTH = 1280
# A Xception por último: é a mais lenta.
NETWORKS = ["lstm", "bilstm", "bigru", "irnn", "transformer", "conv_rnn", "conv_lstm", "conv_gru", "xception"]
MEANS = {"CNN+RNN": "RNN", "CNN+LSTM": "LSTM", "CNN+GRU": "GRU"}
MODELS = [n.upper() for n in NETWORKS] + list(MEANS)


class XceptionAligned(XceptionColSeq):
    """A mesma rede da A14; só a altura da imagem acompanha o número de bytes (40 linhas em vez de 32)."""

    def to_image(self, x):
        image = self.colors[x].permute(0, 2, 1).reshape(-1, 3, x.shape[1] // IMAGE_SIDE, IMAGE_SIDE)
        return image.repeat_interleave(PIXELS_PER_BYTE, 2).repeat_interleave(PIXELS_PER_BYTE, 3)


def fit_network(name, x, labels, tr, va, x_eval, seed, device, train_config):
    """Receita de testes_externos.run_seed (A21), com 1.280 bytes."""
    representation = MODEL_CONFIG["representation"]
    loaders = make_dataloaders(DatasetSplit(x[tr], labels[tr], x[va], labels[va], x[va], labels[va]), BATCH_SIZE,
                               representation, LENGTH, seed)
    set_seed(seed)
    model = XceptionAligned() if name == "xception" else build_model(name, seq_bytes=LENGTH, **MODEL_CONFIG)
    options = {"optimizer_name": "adamax", "max_grad_norm": 0} if name == "xception" else {}
    _, best_epoch = train_model(model, loaders[0], loaders[1], device=device, verbose=False, **{**train_config, **options})
    data = TensorDataset(to_model_tensor(x_eval, representation, LENGTH), torch.zeros(len(x_eval)))
    # Solta a memória do treino antes de prever: na Xception com 320 x 256 pixels, a reserva do treino somada à da previsão
    # passava dos 8 GB da placa e o driver falhava (rodadas de 17 e 18/12/2026). Não muda nenhum número.
    model.zero_grad(set_to_none=True)
    del loaders
    gc.collect()
    torch.cuda.empty_cache()
    probabilities = predict_probabilities(model, DataLoader(data, batch_size=128 if name == "xception" else 1024), device)[1]
    if not np.isfinite(probabilities).all():
        raise FloatingPointError(f"previsões inválidas em {name}, seed {seed}")
    return probabilities.astype(np.float32), best_epoch


def run(features, labels, x24, x_ext, test):
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    train_config = dict(TRAIN_CONFIG, epochs=1) if test else TRAIN_CONFIG
    partial = OUTPUT_DIR / ("parciais_teste" if test else "parciais")
    partial.mkdir(parents=True, exist_ok=True)
    print(f"dispositivo: {device}", flush=True)
    outside = np.concatenate([x24, x_ext])[:500 if test else None]
    x, external = align(features)[0].astype(np.uint8), align(outside)[0].astype(np.uint8)
    index = np.arange(len(labels)).reshape(-1, 1)

    rounds = []
    families = load_families(features, labels)
    for seed in SEEDS[:1] if test else SEEDS:
        split = split_dataset(index, labels, random_state=seed)
        tr, va, te = (s[:, 0] for s in (split.x_train, split.x_val, split.x_test))
        rounds.append((f"{seed}", seed, tr, va, te, np.concatenate([x[te], external])))
    for seed in FAMILY_SEEDS[:1] if test else FAMILY_SEEDS:
        folds = assign_folds(labels, families, seed)["familia"]
        for k in range(1 if test else N_FOLDS):
            te = np.flatnonzero(folds == k)
            va = np.flatnonzero(folds == (k + 1) % N_FOLDS)
            tr = np.flatnonzero((folds != k) & (folds != (k + 1) % N_FOLDS))
            assert not (set(families[tr]) & set(families[te])) - {0}, "família do teste no treino"
            rounds.append((f"familias_{seed}_{k}", seed, tr, va, te, x[te]))

    for name in NETWORKS:
        for round_name, seed, tr, va, te, x_eval in rounds:
            path = partial / f"{round_name}_{name.upper()}.npz"
            if path.exists():
                continue
            start = time.perf_counter()
            p, best_epoch = fit_network(name, x, labels, tr, va, x_eval, seed, device, train_config)
            np.savez_compressed(path, p=p, te=te, best_epoch=best_epoch)
            print(f"{name} {round_name}: melhor época {best_epoch}, {time.perf_counter() - start:.0f} s", flush=True)
            torch.cuda.empty_cache()


def load_aligned():
    """({modelo: (seeds, amostras)}, {modelo: {rodada: (índices, probabilidades)}}) com os bytes alinhados."""
    partial = OUTPUT_DIR / "parciais"
    cubes = {n.upper(): np.stack([np.load(partial / f"{s}_{n.upper()}.npz")["p"] for s in SEEDS]) for n in NETWORKS}
    a43 = [np.load(RESULTS / "recorrentes_alinhadas" / "parciais" / f"{s}.npz") for s in SEEDS]
    saved = {**cubes, **{m: np.stack([d[f"{m}_ALINHADO"] for d in a43]) for m in ["RNN", "GRU"]}}
    cubes |= {mean: (saved["XCEPTION"] + saved[other]) / 2 for mean, other in MEANS.items()}

    rounds = {m: {} for m in MODELS}
    for seed in FAMILY_SEEDS:
        for k in range(N_FOLDS):
            data = {n.upper(): np.load(partial / f"familias_{seed}_{k}_{n.upper()}.npz") for n in NETWORKS}
            a47 = np.load(RESULTS / "familias_restantes" / "parciais" / f"{seed}_{k}.npz")
            te = a47["te"]
            assert all(np.array_equal(d["te"], te) for d in data.values()), "amostras diferentes das da A47"
            p = {m: d["p"] for m, d in data.items()} | {m: a47[f"{m}_ALINHADO"] for m in ["RNN", "GRU"]}
            p |= {mean: (p["XCEPTION"] + p[other]) / 2 for mean, other in MEANS.items()}
            for m in MODELS:
                rounds[m][f"{seed}-{k}"] = (te, p[m])
    return cubes, rounds


def load_raw(labels, n_2024):
    """{modelo: (seeds, [teste interno, 2024, externos])} com os bytes crus, das previsões já salvas."""
    p24 = pd.read_csv(RESULTS / "teste_externo_2024" / "previsoes.csv")
    p24 = p24[p24.set == "externo"].assign(round=lambda d: d.seed.astype(str))
    hybrids = a15.load_scenario("principal_tcc")
    p24 = pd.concat([p24[p24.model.isin(["LSTM", "BILSTM", "BIGRU", "IRNN", "TRANSFORMER"])],
                     hybrids[(hybrids.set == "externo") & hybrids.model.isin(["XCEPTION", "CONV_RNN", "CONV_LSTM", "CONV_GRU",
                                                                             *MEANS])]])
    in_2024 = {key: g.sort_values("sample").probability.to_numpy() for key, g in p24.groupby(["model", "round"])}
    cubes = {}
    for m in MODELS:
        rows = []
        for seed in SEEDS:
            folder = RESULTS / "testes_externos" / "parciais"
            saved = ((np.load(folder / f"{seed}_XCEPTION.npy") + np.load(folder / f"{seed}_{MEANS[m]}.npy")) / 2 if m in MEANS
                     else np.load(folder / f"{seed}_{m}.npy"))
            n_test = len(split_dataset(np.arange(len(labels)).reshape(-1, 1), labels, random_state=seed).y_test)
            g = in_2024[(m, str(seed))]
            assert len(g) == n_2024, (m, seed, len(g))
            rows.append(np.r_[saved[:n_test], g, saved[n_test:]])
        cubes[m] = np.stack(rows)
    return cubes


def raw_families():
    """Acurácia balanceada por rodada com bytes crus e famílias nunca vistas, como no site (site_modelos/rodadas.csv)."""
    new = pd.read_csv(RESULTS / "novas_arquiteturas" / "metricas_por_rodada.csv")
    new = new[(new.protocol == "familia") & new.model.isin(["LSTM", "BILSTM", "BIGRU", "IRNN", "TRANSFORMER"])]
    hybrid = pd.read_csv(RESULTS / "combinacoes_cnn_rnn" / "metricas_por_rodada.csv")
    hybrid = hybrid[(hybrid.scenario == "familia_tcc") & hybrid.model.isin(["XCEPTION", "CONV_RNN", "CONV_LSTM", "CONV_GRU", *MEANS])]
    return pd.concat([d[["model", "round", "balanced_accuracy"]] for d in (new, hybrid)]).rename(columns={"round": "rodada"})


def summarize(labels, y24, info24, info):
    aligned, aligned_rounds = load_aligned()
    cubes = {f"{m}_ALINHADO": c for m, c in aligned.items()} | {f"{m}_BYTES": c for m, c in load_raw(labels, len(y24)).items()}
    assert len({c.shape for c in cubes.values()}) == 1, {m: c.shape for m, c in cubes.items()}
    index = np.arange(len(labels)).reshape(-1, 1)
    rows, tests = [], []
    for k, seed in enumerate(SEEDS):
        y = split_dataset(index, labels, random_state=seed).y_test
        rows += [{"teste": "mesma_coleta", "rodada": str(seed), "model": m, "balanced_accuracy": balanced_accuracy(y, c[k, :len(y)])}
                 for m, c in cubes.items()]
    n_test = len(y)
    rows += [{"teste": "familias", "rodada": r, "model": f"{m}_ALINHADO", "balanced_accuracy": balanced_accuracy(labels[te], p)}
             for m, by_round in aligned_rounds.items() for r, (te, p) in by_round.items()]
    raw = raw_families()
    rows += [{"teste": "familias", "rodada": r, "model": f"{m}_BYTES", "balanced_accuracy": b}
             for m, r, b in zip(raw.model, raw.rodada, raw.balanced_accuracy)]

    rng = np.random.default_rng(0)
    sets = {"2024": (np.flatnonzero(info24.GR == 1), np.flatnonzero(info24.GR == 0),
                     info24.family[info24.GR == 1].to_numpy(), n_test)}
    for name, (pos, neg) in test_sets(info).items():
        fam = np.arange(len(pos)) if name == "outras_fontes" else info.family.to_numpy()[pos]
        sets[name] = (pos, neg, fam, n_test + len(y24))
    for name, (pos, neg, fam, offset) in sets.items():
        observed, _, two = two_level({m: c[:, offset:] for m, c in cubes.items()}, pos, neg, fam, rng)
        for m, c in cubes.items():
            p = c[:, offset:] >= 0.5
            ba = (p[:, pos].mean(1) + 1 - p[:, neg].mean(1)) / 2
            rows += [{"teste": name, "rodada": str(s), "model": m, "balanced_accuracy": v} for s, v in zip(SEEDS, ba)]
        for m in MODELS:
            a, b = f"{m}_ALINHADO", f"{m}_BYTES"
            d = two[a] - two[b]
            low, high = np.percentile(d, [2.5, 97.5])
            tests.append({"conjunto": name, "a": a, "b": b, "diferenca": observed[a] - observed[b], "ic95_low": low,
                          "ic95_high": high, "p": max(2 * min((d <= 0).mean(), (d >= 0).mean()), 1 / N_BOOTSTRAP)})
    table = pd.DataFrame(rows)
    counts = table.groupby(["teste", "model"]).rodada.nunique().unstack(0)
    assert (counts["familias"] == 25).all() and (counts.drop(columns="familias") == 20).all().all(), counts
    for test, ratio in [("mesma_coleta", 0.15 / 0.70), ("familias", 0.20 / 0.60)]:
        wide = table[table.teste == test].pivot(index="rodada", columns="model", values="balanced_accuracy")
        for m in MODELS:
            a, b = f"{m}_ALINHADO", f"{m}_BYTES"
            t = corrected_paired_test((wide[a] - wide[b]).to_numpy(), ratio)
            tests.append({"conjunto": test, "a": a, "b": b, "diferenca": t["mean_difference"], "ic95_low": t["ci_low"],
                          "ic95_high": t["ci_high"], "p": t["p_corrected"]})
    tests = pd.DataFrame(tests)
    tests["p_holm"] = tests.groupby("conjunto").p.transform(holm)
    order = ["mesma_coleta", "familias", "2024", "rands", "outras_fontes"]
    summary = table.groupby(["model", "teste"]).balanced_accuracy.mean().unstack()[order]

    table.to_csv(OUTPUT_DIR / "metricas_por_rodada.csv", index=False)
    tests.to_csv(OUTPUT_DIR / "comparacoes.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "resumo.csv")
    with pd.option_context("display.width", 220, "display.max_rows", 100):
        print("\nAcurácia balanceada média:\n", summary.round(3))
        print("\nComparações:\n", tests.round(4).to_string(index=False))
    print(f"\nSaídas em {OUTPUT_DIR}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--teste", action="store_true")
    parser.add_argument("--resumo", action="store_true")
    args = parser.parse_args()
    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    x24, y24, info24 = load_2024(features)
    x_ext, info = load_external()
    if not args.resumo:
        run(features, labels, x24, x_ext, args.teste)
    if not args.teste:
        summarize(labels, y24, info24, info)


if __name__ == "__main__":
    main()
