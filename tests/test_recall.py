import numpy as np

from hbc.sim.network import CA3Sim


def test_cued_pattern_beats_the_other_pattern():
    sim = CA3Sim(n=400, seed=1, p_ee=0.4, p_ei=0.4, p_ie=0.4, p_ii=0.4, depol_mV=35, pattern_frac=0.1, bg_rate_hz=20)
    sim.store_patterns(3, seed=1)
    margins = []
    for index, pattern in enumerate(sim.patterns):
        score = sim.recall(pattern, cue_fraction=0.5, cue_nA=0.8)
        own = score.overlaps[f"pattern_{index}"]
        other = max(value for key, value in score.overlaps.items() if key != f"pattern_{index}")
        rates = score.rates_hz[: sim.n_exc]
        mask = np.ones(sim.n_exc, dtype=bool)
        mask[pattern] = False
        assert rates[pattern].mean() > rates[mask].mean()
        margins.append(own - other)
    assert min(margins) > 0.05
