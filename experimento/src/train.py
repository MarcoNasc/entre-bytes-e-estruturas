"""Laço de treino: BCEWithLogits + Adam, com clipping de gradiente, redução da
taxa de aprendizado, early stopping e restauração do melhor modelo.

Decisões em ../DECISOES.md (D5).
"""

import copy
import math

import torch
import torch.nn as nn

from src.evaluate import compute_metrics, predict_probabilities


def train_model(
    model,
    train_loader,
    val_loader,
    epochs,
    learning_rate,
    device,
    max_grad_norm=1.0,
    patience=15,
    weight_decay=0.0,
    verbose=True,
    optimizer_name="adam",
):
    """Treina e devolve (histórico por época, época do melhor modelo).

    Ao final, o modelo fica com os pesos da época de menor loss de validação,
    não com os da última época.
    """
    criterion = nn.BCEWithLogitsLoss()
    optimizer = make_optimizer(optimizer_name, model, learning_rate, weight_decay)
    # Metade da taxa de aprendizado quando a validação para de melhorar.
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer, mode="min", factor=0.5, patience=max(1, patience // 3)
    )

    model.to(device)
    history = []
    best_val_loss = math.inf
    best_state = copy.deepcopy(model.state_dict())
    best_epoch = 0
    epochs_without_improvement = 0

    for epoch in range(1, epochs + 1):
        train_loss, max_grad, _ = train_one_epoch(
            model, train_loader, criterion, optimizer, device, max_grad_norm
        )
        val_loss, val_labels, val_probabilities = calculate_loss(model, val_loader, criterion, device)
        if not math.isfinite(val_loss):
            # Os pesos viraram NaN/inf e não se recuperam: para aqui e fica com a melhor época
            # anterior. A época é registrada com val_loss não finita, para contar as divergências.
            history.append({"epoch": epoch, "train_loss": train_loss, "val_loss": val_loss,
                            "max_grad_norm_before_clip": max_grad})
            print(f"Training diverged at epoch {epoch}; keeping epoch {best_epoch}.", flush=True)
            break
        val_metrics = compute_metrics(val_labels, val_probabilities)
        current_lr = optimizer.param_groups[0]["lr"]
        scheduler.step(val_loss)

        history.append(
            {
                "epoch": epoch,
                "train_loss": train_loss,
                "val_loss": val_loss,
                "val_accuracy": val_metrics["accuracy"],
                "val_auc": val_metrics["auc"],
                "learning_rate": current_lr,
                "max_grad_norm_before_clip": max_grad,
            }
        )

        improved = val_loss < best_val_loss - 1e-4
        if improved:
            best_val_loss = val_loss
            best_state = copy.deepcopy(model.state_dict())
            best_epoch = epoch
            epochs_without_improvement = 0
        else:
            epochs_without_improvement += 1

        if verbose:
            print(
                f"Epoch {epoch:03d}/{epochs} "
                f"| train loss: {train_loss:.4f} "
                f"| val loss: {val_loss:.4f} "
                f"| val acc: {val_metrics['accuracy']:.4f} "
                f"| val auc: {val_metrics['auc']:.4f}"
                f"{' *' if improved else ''}"
            )

        if patience and epochs_without_improvement >= patience:
            if verbose:
                print(f"Early stopping: no val loss improvement for {patience} epochs.")
            break

    model.load_state_dict(best_state)
    return history, best_epoch


def make_optimizer(name, model, learning_rate, weight_decay=0.0):
    if name == "adam":
        return torch.optim.Adam(model.parameters(), lr=learning_rate, weight_decay=weight_decay)
    if name == "adamax":  # o da Xception ColSeq; epsilon padrão do Keras
        return torch.optim.Adamax(model.parameters(), lr=learning_rate, eps=1e-7, weight_decay=weight_decay)
    raise ValueError("optimizer_name must be 'adam' or 'adamax'")


def train_model_article_rule(
    model,
    train_loader,
    learning_rate,
    device,
    epochs=35,
    patience=10,
    min_delta=0.001,
    max_grad_norm=1.0,
    optimizer_name="adam",
):
    """Regra de parada de Moreira, Moreira e Sales Jr. (2023), como o EarlyStopping do Keras.

    Para quando a acurácia de TREINO não sobe mais que min_delta por `patience` épocas. Não usa
    validação, não reduz a taxa de aprendizado e fica com os pesos da última época: o artigo não
    cita restore_best_weights, que é falso por padrão. Devolve o histórico por época.
    """
    criterion = nn.BCEWithLogitsLoss()
    optimizer = make_optimizer(optimizer_name, model, learning_rate)
    model.to(device)
    history = []
    best_accuracy, epochs_without_improvement = -math.inf, 0

    for epoch in range(1, epochs + 1):
        train_loss, max_grad, train_accuracy = train_one_epoch(
            model, train_loader, criterion, optimizer, device, max_grad_norm
        )
        history.append({"epoch": epoch, "train_loss": train_loss, "train_accuracy": train_accuracy,
                        "max_grad_norm_before_clip": max_grad})
        if not math.isfinite(train_loss):
            raise FloatingPointError(f"Training diverged at epoch {epoch}.")
        if train_accuracy - min_delta > best_accuracy:
            best_accuracy, epochs_without_improvement = train_accuracy, 0
        else:
            epochs_without_improvement += 1
            if epochs_without_improvement >= patience:
                break
    return history


def train_one_epoch(model, data_loader, criterion, optimizer, device, max_grad_norm):
    """Uma passada pelo treino. Devolve a loss média, a maior norma de gradiente
    observada (antes do clipping), útil para diagnosticar explosão de gradiente, e a
    acurácia acumulada ao longo da época, com os pesos ainda mudando (como no Keras)."""
    model.train()
    total_loss = 0.0
    max_grad = 0.0
    correct = 0

    for features, labels in data_loader:
        features = features.to(device)
        labels = labels.to(device)

        optimizer.zero_grad()
        logits = model(features)
        loss = criterion(logits, labels)
        loss.backward()

        if max_grad_norm and max_grad_norm > 0:
            grad_norm = torch.nn.utils.clip_grad_norm_(model.parameters(), max_grad_norm)
        else:
            grad_norm = torch.nn.utils.clip_grad_norm_(model.parameters(), float("inf"))
        max_grad = max(max_grad, float(grad_norm))

        optimizer.step()
        total_loss += loss.item() * features.size(0)
        correct += ((logits.detach() >= 0) == (labels == 1)).sum().item()

    samples = len(data_loader.dataset)
    return total_loss / samples, max_grad, correct / samples


def calculate_loss(model, data_loader, criterion, device):
    labels, probabilities, logits = predict_probabilities(model, data_loader, device, return_logits=True)
    loss = criterion(
        torch.tensor(logits, dtype=torch.float32),
        torch.tensor(labels, dtype=torch.float32),
    ).item()
    return loss, labels, probabilities
