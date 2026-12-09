import numpy as np

from hippowrite import (LoopConfig, TrialConfig, World, WriteConfig, electrode_layout,
                        local_update, orth_write, proj_W, reach, recall_ok, smooth_pattern,
                        stimulate, trial)

WORLD = World()


def _pats(rng, k=6, ls=0.3):
    return np.array([smooth_pattern(WORLD, rng, ls) for _ in range(k)])


def test_projection_rule_stores_smooth_patterns():
    rng = np.random.default_rng(0)
    pats = _pats(rng)
    W = proj_W(pats)
    assert all(recall_ok(W, p, rng) for p in pats)


def test_local_delta_with_unit_rate_makes_state_a_fixed_point():
    rng = np.random.default_rng(1)
    s = smooth_pattern(WORLD, rng, 0.3)
    W = local_update(np.zeros((WORLD.n, WORLD.n)), s, "local_delta", 1.0)
    assert np.all(np.sign(W @ s) == s)


def test_orth_write_barely_moves_protected_patterns():
    # Not exact: zeroing the diagonal after the update leaks a little into the old subspace.
    rng = np.random.default_rng(2)
    pats = _pats(rng)
    W0 = proj_W(pats)
    W = orth_write(W0, pats, [smooth_pattern(WORLD, rng, 0.3) for _ in range(20)])
    assert np.abs(W @ pats.T - W0 @ pats.T).max() < 0.1 * np.abs(W0 @ pats.T).mean()


def test_zero_amplitude_stimulation_does_not_reach_target():
    rng = np.random.default_rng(3)
    pats = _pats(rng)
    R = reach(WORLD, electrode_layout(64), 0.1)
    tgt = smooth_pattern(WORLD, rng, 0.3)
    s, _, _ = stimulate(proj_W(pats), R, tgt, rng, LoopConfig(amp=0.0))
    assert abs(s @ tgt) / WORLD.n < 0.5


def test_trial_is_reproducible_and_controls_are_clean():
    tc, loop, wc = TrialConfig(nostim=True), LoopConfig(), WriteConfig()
    a = trial(WORLD, 7, tc, loop, wc)
    b = trial(WORLD, 7, tc, loop, wc)
    assert a == b
    assert a["new_before"] == 0.0 and a["nostim"] == 0.0
