"""Métricas de avaliação e escolha de limiar. Decisões em ../DECISOES.md (D7)."""

import numpy as np
import torch
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)


def predict_probabilities(model, data_loader, device, return_logits=False):
    """Probabilidade de ransomware para cada amostra do loader."""
    model.eval()
    all_labels, all_logits = [], []

    with torch.no_grad():
        for features, labels in data_loader:
            logits = model(features.to(device))
            all_logits.append(logits.float().cpu().numpy())
            all_labels.append(labels.numpy())

    labels = np.concatenate(all_labels).astype(int)
    logits = np.concatenate(all_logits)
    probabilities = 1.0 / (1.0 + np.exp(-logits))
    if return_logits:
        return labels, probabilities, logits
    return labels, probabilities


def choose_threshold(labels, probabilities):
    """Limiar que maximiza o índice de Youden (TPR - FPR) na validação.

    Nunca é escolhido no teste: assim o teste continua sendo uma medida honesta.
    """
    if len(np.unique(labels)) < 2:
        return 0.5
    fpr, tpr, thresholds = roc_curve(labels, probabilities)
    best = np.argmax(tpr - fpr)
    return float(np.clip(thresholds[best], 0.0, 1.0))


def compute_metrics(labels, probabilities, threshold=0.5):
    labels = np.asarray(labels).astype(int)
    probabilities = np.asarray(probabilities)
    predictions = (probabilities >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(labels, predictions, labels=[0, 1]).ravel()

    # AUC não depende do limiar: mede se o modelo ordena ransomware acima de goodware.
    auc = roc_auc_score(labels, probabilities) if len(np.unique(labels)) == 2 else float("nan")

    return {
        "accuracy": accuracy_score(labels, predictions),
        "balanced_accuracy": balanced_accuracy_score(labels, predictions),
        "precision": precision_score(labels, predictions, zero_division=0),
        "recall": recall_score(labels, predictions, zero_division=0),
        "f1": f1_score(labels, predictions, zero_division=0),
        "auc": auc,
        "threshold": threshold,
        "true_negative": int(tn),
        "false_positive": int(fp),
        "false_negative": int(fn),
        "true_positive": int(tp),
    }
