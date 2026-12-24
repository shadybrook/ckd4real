"""Classifiers used on binned population vectors and short spike sequences."""

from __future__ import annotations

import numpy as np
import torch
from sklearn.base import clone
from sklearn.decomposition import FactorAnalysis
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import LabelEncoder, StandardScaler


def _splits(y: np.ndarray, n_splits: int, seed: int) -> StratifiedKFold | None:
    y = np.asarray(y)
    _, counts = np.unique(y, return_counts=True)
    if counts.min() < 2:
        return None
    folds = int(min(n_splits, counts.min()))
    if folds < 2:
        return None
    return StratifiedKFold(n_splits=folds, shuffle=True, random_state=seed)


def _accuracy(estimator, X, y, seed: int, n_splits: int = 5) -> float | None:
    folder = _splits(y, n_splits, seed)
    if folder is None:
        return None
    scores = []
    for train, test in folder.split(X, y):
        model = clone(estimator)
        model.fit(X[train], y[train])
        pred = model.predict(X[test])
        scores.append(float(np.mean(pred == y[test])))
    return float(np.mean(scores))


def logistic_regression():
    return Pipeline(
        [
            ("scale", StandardScaler()),
            (
                "clf",
                LogisticRegression(max_iter=400, solver="lbfgs"),
            ),
        ]
    )


def lda():
    return Pipeline(
        [
            ("scale", StandardScaler()),
            ("clf", LinearDiscriminantAnalysis(solver="lsqr", shrinkage="auto")),
        ]
    )


def factor_analysis_logistic(n_factors: int = 5):
    # n_components is reset per matrix so a wide session does not request
    # more factors than features.
    return ("factor_analysis", n_factors)


def _fa_pipeline(n_features: int, n_samples: int, n_factors: int) -> Pipeline | None:
    cap = min(n_features, n_samples - 1, n_factors)
    if cap < 1 or n_features < 2:
        return None
    return Pipeline(
        [
            ("scale", StandardScaler()),
            ("fa", FactorAnalysis(n_components=cap, random_state=0)),
            ("clf", LogisticRegression(max_iter=400, solver="lbfgs")),
        ]
    )


def cv_accuracy(X: np.ndarray, y: np.ndarray, kind: str, seed: int = 0) -> float | None:
    y = np.asarray(y)
    if kind == "logreg":
        return _accuracy(logistic_regression(), X, y, seed)
    if kind == "lda":
        return _accuracy(lda(), X, y, seed)
    if kind == "factor_analysis":
        pipe = _fa_pipeline(X.shape[1], X.shape[0], 5)
        if pipe is None:
            return None
        return _accuracy(pipe, X, y, seed)
    raise ValueError(kind)


class _SequenceNet(torch.nn.Module):
    def __init__(self, n_in: int, n_hidden: int, n_classes: int):
        super().__init__()
        self.gru = torch.nn.GRU(n_in, n_hidden, batch_first=True)
        self.fc = torch.nn.Linear(n_hidden, n_classes)

    def forward(self, x):
        out, _ = self.gru(x)
        return self.fc(out[:, -1])


def gru_cv_accuracy(
    sequences: np.ndarray,
    labels,
    seed: int = 0,
    epochs: int = 12,
    hidden: int = 16,
) -> float | None:
    """sequences: (trials, bins, units). A small GRU, not a Gaussian-process factor model."""
    encoder = LabelEncoder()
    y = encoder.fit_transform(np.asarray(labels))
    folder = _splits(y, 5, seed)
    if folder is None:
        return None
    scores = []
    for train, test in folder.split(sequences, y):
        scores.append(
            _fit_gru(sequences[train], y[train], sequences[test], y[test], seed, epochs, hidden, len(encoder.classes_))
        )
    return float(np.mean(scores))


def _fit_gru(x_train, y_train, x_test, y_test, seed, epochs, hidden, n_classes) -> float:
    torch.manual_seed(seed)
    mean = x_train.mean(axis=(0, 1), keepdims=True)
    std = x_train.std(axis=(0, 1), keepdims=True)
    std[std < 1e-6] = 1.0
    x_train = (x_train - mean) / std
    x_test = (x_test - mean) / std
    device = torch.device("cpu")
    model = _SequenceNet(x_train.shape[-1], hidden, n_classes).to(device)
    opt = torch.optim.Adam(model.parameters(), lr=1e-2)
    loss_fn = torch.nn.CrossEntropyLoss()
    xt = torch.tensor(x_train, dtype=torch.float32, device=device)
    yt = torch.tensor(y_train, dtype=torch.long, device=device)
    model.train()
    for _ in range(epochs):
        opt.zero_grad()
        loss = loss_fn(model(xt), yt)
        loss.backward()
        opt.step()
    model.eval()
    with torch.no_grad():
        pred = model(torch.tensor(x_test, dtype=torch.float32, device=device)).argmax(dim=1).cpu().numpy()
    return float(np.mean(pred == y_test))
