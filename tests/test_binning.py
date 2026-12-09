import numpy as np

from hbc.data.binning import annotations_from_events, bin_times, trial_counts
from hbc.data.nwb_load import _shift_broken_clock


def test_bin_times_land_in_the_window():
    counts = bin_times([0.05, 0.15, 0.95], 0.0, 1.0, 0.1)
    assert len(counts) == 10
    assert counts[0] == 1
    assert counts[1] == 1
    assert counts[9] == 1
    assert counts.sum() == 3


def test_alignment_uses_annotation_onset():
    spikes = [np.array([1.05, 1.25, 2.05])]
    annotations = annotations_from_events([1.0, 2.0], [0.2, 0.2], ["a", "b"])
    counts = trial_counts(spikes, annotations.onset, window=0.2, bin_size=0.2)
    assert counts.shape == (2, 1)
    assert counts[0, 0] == 1
    assert counts[1, 0] == 1


def test_huge_spike_clock_is_shifted_onto_zero():
    shifted = _shift_broken_clock([np.array([-7.0e12, -7.0e12 + 2.5])])
    assert abs(shifted[0][0]) < 1e-6
    assert abs(shifted[0][1] - 2.5) < 1e-6
    kept = _shift_broken_clock([np.array([0.1, 1.2])])
    assert kept[0][0] == 0.1
