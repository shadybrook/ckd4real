import numpy as np

from hbc.decode.evaluate import chance, permutation_pvalue
from hbc.decode.models import cv_accuracy


def test_separable_population_beats_chance():
    rng = np.random.default_rng(0)
    first = rng.normal(0.0, 0.3, size=(40, 6))
    second = rng.normal(3.0, 0.3, size=(40, 6))
    samples = np.vstack([first, second])
    labels = np.array(["a"] * 40 + ["b"] * 40)
    observed = cv_accuracy(samples, labels, "logreg", seed=0)
    assert observed is not None
    assert observed > 0.9

    def score(y):
        return cv_accuracy(samples, y, "logreg", seed=0)

    p_value = permutation_pvalue(score, labels, observed, n_perm=30, seed=1)
    assert p_value < 0.05
    assert chance(labels) == 0.5
