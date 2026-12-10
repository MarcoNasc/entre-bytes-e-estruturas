"""Treinar com mais dados torna o modelo mais difícil de enganar? (A30) Ver ../DECISOES.md.

Repete o ataque de A18 (copiar de programas legítimos os campos que o Windows ignora) contra os
modelos já treinados, antes (só o original, A21) e depois (original + RanDS, A24). Tudo acontece em
memória, sobre os 1.024 bytes: nenhum executável é gravado ou executado.

Definido ANTES de rodar:
  modelos    RANDOM_FOREST, CAMPOS, RNN, GRU e XCEPTION, seeds 42 a 44. As redes usam os pesos salvos;
             os Random Forests são treinados de novo com as mesmas amostras e seeds
  alvos      ransomwares do teste interno e do MarauderMap (fora de qualquer treino)
  doadores   programas legítimos do treino ORIGINAL, os mesmos sorteios para antes e depois
  ataques    nenhum; copiar todos os grupos de 1 doador; melhor de 20 doadores (atacante que consulta
             o modelo atacado)
  métrica    ransomwares detectados (limiar 0,5). Análise descritiva

Uso (a partir de experimento/, ambiente torch, depois de treino_ampliado.py):
    python analises/adulteracao_ampliado.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from torch.utils.data import DataLoader, TensorDataset

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.adulteracao_cabecalho import GROUPS, N_DONORS, tamper  # noqa: E402
from analises.testes_externos import decode_fields_padded  # noqa: E402
from analises.treino_ampliado import (OLD_WEIGHTS, SEEDS, WEIGHTS_DIR, indices, load_pool,  # noqa: E402
                                      partial, plan, split_indices)
from analises.vieses_redes import MODEL_CONFIG  # noqa: E402
from src.baselines import build_baselines  # noqa: E402
from src.dataset import to_model_tensor  # noqa: E402
from src.evaluate import predict_probabilities  # noqa: E402
from src.models import build_model  # noqa: E402

OUTPUT_DIR = EXPERIMENT_DIR / "results" / "analises" / "adulteracao_ampliado"
MODELS = ["RANDOM_FOREST", "CAMPOS", "RNN", "GRU", "XCEPTION"]
PHASES = {"antes": "antes", "depois": "ampliado"}


def attack(rows, donors):
    """Cada linha recebe os campos do doador correspondente. O zero no fim evita erro de índice nos
    cabeçalhos externos cuja tabela de seções passa dos 1.024 bytes."""
    pad = lambda row: np.concatenate([row, np.zeros(1024, row.dtype)])
    return np.stack([tamper(pad(row), GROUPS, pad(d))[:1024] for row, d in zip(rows, donors)])


def load_models(phase, seed, train, features, labels, fields, device):
    """{nome: função que recebe bytes (N, 1024) e devolve a probabilidade de ransomware}."""
    predictors = {}
    for name, matrix in [("RANDOM_FOREST", features), ("CAMPOS", fields)]:
        forest = build_baselines(seed)["RANDOM_FOREST"].fit(matrix[train].astype(float), labels[train])
        if name == "CAMPOS":
            predictors[name] = lambda x, m=forest: m.predict_proba(decode_fields_padded(x).to_numpy())[:, 1]
        else:
            predictors[name] = lambda x, m=forest: m.predict_proba(x.astype(float))[:, 1]
    for name in ["rnn", "gru", "xception"]:
        path = (OLD_WEIGHTS / f"{seed}_{name}.pt" if phase == "antes"
                else WEIGHTS_DIR / f"ampliado_{seed}_{name}.pt")
        model = build_model(name, **MODEL_CONFIG)
        model.load_state_dict(torch.load(path, map_location="cpu", weights_only=True))
        model.to(device).eval()

        def predict(x, m=model):
            data = TensorDataset(to_model_tensor(x, MODEL_CONFIG["representation"], 1024), torch.zeros(len(x)))
            return predict_probabilities(m, DataLoader(data, batch_size=64), device)[1]

        predictors[name.upper()] = predict
    return predictors


def main():
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    features, meta, fields, _ = load_pool()
    runs, labels = plan(meta)
    original = indices(meta, "original", 0, 1)
    rows = []
    for seed in SEEDS:
        o_train, _, o_test = split_indices(original, labels, seed)
        trains = {"antes": o_train, "depois": runs["ampliado", seed]["train"]}
        donor_pool = features[o_train[labels[o_train] == 0]]
        targets = {"interno": o_test[labels[o_test] == 1], "maraudermap": indices(meta, "maraudermap", 1)}
        rng = np.random.default_rng(seed)
        versions = {}
        for set_name, i in targets.items():
            x = features[i]
            tries = [attack(x, donor_pool[rng.integers(0, len(donor_pool), len(x))]) for _ in range(N_DONORS + 1)]
            versions[set_name] = (x, tries[0], tries[1:])
        for phase, train in trains.items():
            predictors = load_models(phase, seed, train, features, labels, fields, device)
            for set_name, (x, copied, tries) in versions.items():
                for model, predict in predictors.items():
                    clean = predict(x)
                    # Confere que o modelo carregado é o mesmo que gerou as previsões salvas.
                    saved = np.load(partial(PHASES[phase], seed, model))[targets[set_name]]
                    agreement = np.mean((clean >= 0.5) == (saved >= 0.5))
                    assert agreement > 0.99, f"{phase} {seed} {model} {set_name}: {agreement:.4f}"
                    best = np.min([predict(t) for t in tries], axis=0)
                    for name, p in [("nenhum", clean), ("copiar", predict(copied)), ("melhor_de_20", best)]:
                        rows.append({"seed": seed, "fase": phase, "set": set_name, "model": model, "ataque": name,
                                     "amostras": len(x), "detectado": (p >= 0.5).mean()})
            del predictors
            torch.cuda.empty_cache()
            print(f"seed {seed} {phase} concluído", flush=True)
    table = pd.DataFrame(rows)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUTPUT_DIR / "metricas_por_seed.csv", index=False)
    means = table.groupby(["set", "model", "fase", "ataque"]).detectado.mean().unstack("ataque")
    print(means[["nenhum", "copiar", "melhor_de_20"]].round(3).to_string())
    print(f"\nSaídas em {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
