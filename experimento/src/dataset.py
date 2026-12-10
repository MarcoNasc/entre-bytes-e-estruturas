"""Leitura do CSV, remoção de duplicatas, divisão estratificada e DataLoaders.

Decisões documentadas em ../DECISOES.md (D1, D2, D4).
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd
import torch
from sklearn.model_selection import train_test_split
from torch.utils.data import DataLoader, TensorDataset


# Colunas que não podem entrar no modelo: ID e family revelam a classe,
# filename é só identificação. GR é o rótulo.
METADATA_COLUMNS = {"id", "filename", "gr", "family"}


@dataclass
class DatasetSplit:
    x_train: np.ndarray
    y_train: np.ndarray
    x_val: np.ndarray
    y_val: np.ndarray
    x_test: np.ndarray
    y_test: np.ndarray


def find_feature_columns(dataframe):
    return [column for column in dataframe.columns if column.lower() not in METADATA_COLUMNS]


def load_csv_dataset(csv_path, target_column="GR", deduplicate=True):
    """Devolve bytes crus (uint8, 0-255), rótulos (0/1) e um relatório da limpeza.

    Os bytes ficam como inteiros: a conversão para a representação de entrada
    (embedding ou valor normalizado) é feita depois, em make_dataloaders.
    """
    dataframe = pd.read_csv(csv_path)

    if target_column not in dataframe.columns:
        raise ValueError(f"Target column '{target_column}' was not found in the CSV file.")

    feature_columns = find_feature_columns(dataframe)
    if not feature_columns:
        raise ValueError("No feature columns were found. Check the CSV format.")

    features = dataframe[feature_columns].apply(pd.to_numeric, errors="coerce")
    if features.isnull().any().any():
        raise ValueError("Some feature values are not numeric or are missing.")
    if features.min().min() < 0 or features.max().max() > 255:
        raise ValueError("Feature values must be bytes in the range 0-255.")

    features = features.to_numpy(dtype=np.uint8)
    labels = dataframe[target_column].astype(int).to_numpy(dtype=np.int64)

    report = {
        "samples_raw": int(len(labels)),
        "goodware_raw": int((labels == 0).sum()),
        "ransomware_raw": int((labels == 1).sum()),
        "sequence_length": int(features.shape[1]),
    }

    if deduplicate:
        features, labels, dedup_report = remove_duplicates(features, labels)
        report.update(dedup_report)

    report["samples"] = int(len(labels))
    report["goodware"] = int((labels == 0).sum())
    report["ransomware"] = int((labels == 1).sum())
    return features, labels, report


def remove_duplicates(features, labels):
    """Remove amostras com os 1.024 bytes idênticos, mantendo a primeira ocorrência.

    Sem isso, cópias da mesma amostra caem no treino e no teste ao mesmo tempo
    e o teste deixa de medir generalização (D1). Grupos idênticos com rótulos
    diferentes seriam ambíguos e são descartados por inteiro (não ocorrem neste
    dataset, mas a verificação fica para o caso de outra versão dos dados).
    """
    keys = pd.Series([row.tobytes() for row in features])
    labels_per_key = pd.Series(labels).groupby(keys).nunique()
    conflicting_keys = set(labels_per_key[labels_per_key > 1].index)

    is_first = ~keys.duplicated(keep="first").to_numpy()
    is_conflicting = keys.isin(conflicting_keys).to_numpy()
    keep = is_first & ~is_conflicting

    duplicated_mask = keys.duplicated(keep=False).to_numpy()
    report = {
        "rows_in_duplicate_groups": int(duplicated_mask.sum()),
        "duplicate_groups": int(keys[duplicated_mask].nunique()),
        "conflicting_groups": int(len(conflicting_keys)),
        "rows_removed": int((~keep).sum()),
        "goodware_removed": int(((~keep) & (labels == 0)).sum()),
        "ransomware_removed": int(((~keep) & (labels == 1)).sum()),
    }
    return features[keep], labels[keep], report


def split_dataset(features, labels, val_size=0.15, test_size=0.15, random_state=42):
    """Divisão estratificada treino/validação/teste (70/15/15 por padrão)."""
    x_train_val, x_test, y_train_val, y_test = train_test_split(
        features,
        labels,
        test_size=test_size,
        random_state=random_state,
        stratify=labels,
    )

    adjusted_val_size = val_size / (1.0 - test_size)
    x_train, x_val, y_train, y_val = train_test_split(
        x_train_val,
        y_train_val,
        test_size=adjusted_val_size,
        random_state=random_state,
        stratify=y_train_val,
    )
    return DatasetSplit(x_train, y_train, x_val, y_val, x_test, y_test)


def to_model_tensor(features, representation, seq_bytes):
    """Converte bytes crus para o tensor que o modelo recebe, com forma (N, seq_bytes).

    - embedding: inteiros 0-255 (torch.long), consultados numa tabela nn.Embedding (D2);
    - scalar: valor do byte dividido por 255 (a representação original).
    """
    features = features[:, :seq_bytes]
    if representation == "embedding":
        return torch.tensor(features, dtype=torch.long)
    if representation == "scalar":
        return torch.tensor(features.astype(np.float32) / 255.0, dtype=torch.float32)
    raise ValueError("representation must be 'embedding' or 'scalar'")


def make_dataloaders(split, batch_size=32, representation="embedding", seq_bytes=1024, seed=42):
    def loader(x, y, shuffle):
        dataset = TensorDataset(
            to_model_tensor(x, representation, seq_bytes),
            torch.tensor(y, dtype=torch.float32),
        )
        # Gerador próprio: a ordem dos lotes fica reprodutível para cada seed.
        generator = torch.Generator().manual_seed(seed)
        return DataLoader(dataset, batch_size=batch_size, shuffle=shuffle, generator=generator)

    return (
        loader(split.x_train, split.y_train, shuffle=True),
        loader(split.x_val, split.y_val, shuffle=False),
        loader(split.x_test, split.y_test, shuffle=False),
    )
