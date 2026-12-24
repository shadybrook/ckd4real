from hbc.write.closed_loop import electrode_layout, reach, write_trial
from hbc.write.spiking import run_spiking_writes
import numpy as np


def test_closed_loop_write_beats_the_wrong_pattern_control():
    rng = np.random.default_rng(12)
    positions = rng.random((400, 2))
    reach_matrix = reach(positions, electrode_layout(64), 0.1)
    rows = [write_trial(rng, positions, reach_matrix) for _ in range(12)]
    new = np.mean([row["new_recalled"] for row in rows])
    control = np.mean([row["control_recalls_new"] for row in rows])
    assert new > control
    assert new > 0.4


def test_direct_stimulation_beats_a_shuffled_target():
    result = run_spiking_writes(n=400, seed=1, repeats=1)
    direct = next(row for row in result["conditions"] if row["strategy"] == "direct")
    shuffled = next(row for row in result["conditions"] if row["strategy"] == "shuffled_target")
    assert direct["settle_overlap_mean"] > shuffled["settle_overlap_mean"]
    assert result["direct_beats_shuffled"] is True
