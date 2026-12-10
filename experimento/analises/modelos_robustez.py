"""Treino dos quatro modelos usados em A18, A19 e A20.

  RANDOM_FOREST  Random Forest sobre os 1.024 bytes crus (D6)
  CAMPOS         o mesmo Random Forest sobre os 41 campos interpretados do cabeçalho (A11)
  RNN, GRU       configuração proposta

Cada rede recebe um gerador de lotes novo, como em teste_externo_2024.py: com as mesmas seeds e
divisões, os números de lá se repetem.
"""

import sys
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader, TensorDataset

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.vieses_redes import BATCH_SIZE, MODEL_CONFIG, TRAIN_CONFIG  # noqa: E402
from main import set_seed  # noqa: E402
from src.baselines import build_baselines  # noqa: E402
from src.dataset import DatasetSplit, make_dataloaders, to_model_tensor  # noqa: E402
from src.evaluate import predict_probabilities  # noqa: E402
from src.models import build_model  # noqa: E402
from src.pe_fields import decode_fields  # noqa: E402
from src.train import train_model  # noqa: E402

MODELS = ["RANDOM_FOREST", "CAMPOS", "RNN", "GRU"]


def fit_models(seed, x_train, y_train, x_val, y_val, device):
    """Devolve {nome: função que recebe bytes (N, 1024) e devolve a probabilidade de ransomware}."""
    predictors = {}

    forest = build_baselines(seed)["RANDOM_FOREST"].fit(x_train.astype(float), y_train)
    predictors["RANDOM_FOREST"] = lambda x, m=forest: m.predict_proba(x.astype(float))[:, 1]

    fields = build_baselines(seed)["RANDOM_FOREST"].fit(decode_fields(x_train).to_numpy(), y_train)
    predictors["CAMPOS"] = lambda x, m=fields: m.predict_proba(decode_fields(x).to_numpy())[:, 1]

    for name in ("rnn", "gru"):
        loaders = make_dataloaders(DatasetSplit(x_train, y_train, x_val, y_val, x_val, y_val),
                                   BATCH_SIZE, MODEL_CONFIG["representation"], 1024, seed)
        set_seed(seed)
        model = build_model(name, **MODEL_CONFIG)
        train_model(model, loaders[0], loaders[1], device=device, verbose=False, **TRAIN_CONFIG)

        def predict(x, m=model):
            data = TensorDataset(to_model_tensor(x, MODEL_CONFIG["representation"], 1024), torch.zeros(len(x)))
            return predict_probabilities(m, DataLoader(data, batch_size=256), device)[1]

        predictors[name.upper()] = predict

    assert list(predictors) == MODELS
    return predictors


def save_partial(table, path):
    """Grava num arquivo temporário e renomeia: um .csv só existe se estiver completo."""
    temporary = path.with_suffix(".tmp")
    table.to_csv(temporary, index=False)
    temporary.replace(path)


def device_available():
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


def specificity(labels, predicted):
    return float(1 - np.asarray(predicted)[np.asarray(labels) == 0].mean())
