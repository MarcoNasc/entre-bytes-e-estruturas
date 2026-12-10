"""Um atacante consegue escapar da detecção editando o cabeçalho? Ver ../DECISOES.md (seção A18).

Vários campos do cabeçalho PE são ignorados pelo Windows ao carregar um programa comum. Quem
distribui um ransomware pode trocá-los sem mudar o que ele faz. Aqui os modelos são treinados
normalmente e depois avaliados nos ransomwares do teste com esses campos adulterados.

Tudo acontece em memória, sobre os 1.024 bytes: nenhum executável é gravado ou executado.

Definido ANTES de rodar:
  modelos    RANDOM_FOREST, CAMPOS, RNN e GRU (modelos_robustez.py), seeds 42 a 61
  alvos      ransomwares do teste interno e do conjunto de 2024
  grupos     data         data de compilação (TimeDateStamp)
             linker       versão do linker
             checksum     CheckSum do cabeçalho opcional
             cab_dos      cabeçalho DOS, menos a assinatura MZ e o e_lfanew
             stub_rich    stub DOS e Rich header (do byte 64 até a assinatura PE)
             secoes       nomes das seções
             tudo         todos os anteriores juntos
  ataques    zerar        preenche o grupo com zeros
             copiar       copia o grupo de um goodware sorteado do TREINO
             melhor_de_20 (só em "tudo") tenta 20 goodwares e fica com o que mais reduz a nota
                          do modelo atacado; supõe um atacante que consegue consultar o modelo
  métricas   recall (limiar 0,5) e evasão: fração dos ransomwares detectados sem adulteração
             que deixam de ser detectados

É uma análise descritiva, sem teste estatístico.

Uso (a partir de experimento/, ambiente torch):
    python analises/adulteracao_cabecalho.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises import teste_externo_2024 as external_test  # noqa: E402
from analises.modelos_robustez import MODELS, device_available, fit_models, save_partial  # noqa: E402
from analises.vieses_redes import DATA_PATH  # noqa: E402
from src.dataset import load_csv_dataset, split_dataset  # noqa: E402
from src.pe_fields import layout  # noqa: E402

OUTPUT_DIR = EXPERIMENT_DIR / "results" / "analises" / "adulteracao_cabecalho"
SEEDS = list(range(42, 62))
GROUPS = ["data", "linker", "checksum", "cab_dos", "stub_rich", "secoes"]
N_DONORS = 20


def spans(b, group):
    """Trechos (início, fim) que o grupo ocupa neste arquivo."""
    at = layout(b)
    if group == "data":
        return [(at["coff"] + 4, at["coff"] + 8)]
    if group == "linker":
        return [(at["optional"] + 2, at["optional"] + 4)]
    if group == "checksum":
        return [(at["optional"] + 64, at["optional"] + 68)]
    if group == "cab_dos":
        # Em cabeçalhos compactados à mão a assinatura PE começa antes do byte 60: não passar dela.
        return [(2, min(60, at["pe"]))]
    if group == "stub_rich":
        return [(64, at["pe"])] if at["pe"] > 64 else []
    if group == "secoes":
        starts = (at["sections"] + 40 * i for i in range(at["n_sections"]))
        return [(s, s + 8) for s in starts if s + 8 <= len(b)]
    raise ValueError(group)


def tamper(sample, groups, donor=None):
    """Cópia da amostra com os grupos zerados (sem doador) ou copiados do doador.

    Os trechos são localizados no arquivo original. Quando o trecho do doador é menor que o do
    alvo (stub e Rich header têm tamanho variável), o que sobra fica zerado.
    """
    result = sample.copy()
    for group in groups:
        target = spans(sample, group)
        source = spans(donor, group) if donor is not None else []
        for i, (start, end) in enumerate(target):
            result[start:end] = 0
            if i < len(source):
                s0, s1 = source[i]
                n = max(0, min(end - start, s1 - s0, len(result) - start))
                result[start:start + n] = donor[s0:s0 + n]
    # O cabeçalho continua legível: assinatura e posição das partes não mudam.
    assert layout(result) == layout(sample)
    return result


def run_seed(seed, features, labels, x_ext, y_ext, device):
    split = split_dataset(features, labels, random_state=seed)
    predictors = fit_models(seed, split.x_train, split.y_train, split.x_val, split.y_val, device)
    donors = split.x_train[split.y_train == 0]
    targets = {"interno": split.x_test[split.y_test == 1], "externo": x_ext[y_ext == 1]}
    rng = np.random.default_rng(seed)
    frames = []

    for set_name, x in targets.items():
        clean = {m: predictors[m](x) for m in MODELS}

        def add(group, attack, probabilities):
            for m, p in probabilities.items():
                frames.append(pd.DataFrame({"seed": seed, "set": set_name, "model": m, "group": group,
                                            "attack": attack, "sample": np.arange(len(x)),
                                            "clean": clean[m], "probability": p}))

        add("nenhum", "nenhum", clean)
        for group in GROUPS + ["tudo"]:
            groups = GROUPS if group == "tudo" else [group]
            zeroed = np.stack([tamper(row, groups) for row in x])
            add(group, "zerar", {m: predictors[m](zeroed) for m in MODELS})
            chosen = donors[rng.integers(0, len(donors), len(x))]
            copied = np.stack([tamper(row, groups, d) for row, d in zip(x, chosen)])
            add(group, "copiar", {m: predictors[m](copied) for m in MODELS})

        best = {m: np.ones(len(x)) for m in MODELS}
        for _ in range(N_DONORS):
            chosen = donors[rng.integers(0, len(donors), len(x))]
            copied = np.stack([tamper(row, GROUPS, d) for row, d in zip(x, chosen)])
            for m in MODELS:
                best[m] = np.minimum(best[m], predictors[m](copied))
        add("tudo", "melhor_de_20", best)
    return pd.concat(frames, ignore_index=True)


def score(g):
    detected = g.clean >= 0.5
    after = g.probability >= 0.5
    return pd.Series({"recall": after.mean(), "evasion": (detected & ~after).sum() / max(detected.sum(), 1)})


def main():
    device = device_available()
    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    x_ext, y_ext, _ = external_test.load_external(features)
    partial_dir = OUTPUT_DIR / "parciais"
    partial_dir.mkdir(parents=True, exist_ok=True)

    parts = []
    for seed in SEEDS:
        path = partial_dir / f"{seed}.csv"
        if not path.exists():
            save_partial(run_seed(seed, features, labels, x_ext, y_ext, device), path)
            print(f"seed {seed} concluída", flush=True)
        parts.append(pd.read_csv(path))
    predictions = pd.concat(parts, ignore_index=True)

    keys = ["set", "model", "group", "attack", "seed"]
    per_seed = pd.DataFrame([{**dict(zip(keys, k)), **score(g)} for k, g in predictions.groupby(keys)])
    summary = per_seed.groupby(["set", "model", "group", "attack"])[["recall", "evasion"]].agg(["mean", "std"])
    per_seed.to_csv(OUTPUT_DIR / "metricas_por_seed.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "resumo.csv")

    means = per_seed.groupby(["set", "attack", "group", "model"])[["recall", "evasion"]].mean()
    with pd.option_context("display.width", 200, "display.max_rows", 200):
        print("Recall:\n", means.recall.unstack("model")[MODELS].round(3))
        print("\nEvasão:\n", means.evasion.unstack("model")[MODELS].round(3))
    print(f"\nSaídas em {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
