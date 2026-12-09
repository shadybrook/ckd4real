from hbc.sim.side import run_stdp, run_trisynaptic


def test_stdp_changes_the_clamped_pattern_more_than_the_rest():
    result = run_stdp(n=400, rng_seed=0, clamp_ms=150)
    assert result["source"] == "simulation"
    assert result["inside_delta_nA"] > result["outside_delta_nA"]
    assert result["spikes"] > 0


def test_one_dentate_cue_reaches_ca3_and_ca1():
    result = run_trisynaptic(1)
    assert result["n_total"] == 1000
    assert result["source"] == "simulation"
    completed = [
        row
        for row in result["cues"]
        if row["ca3_overlap"] > row["ca3_other"] + 0.2 and row["ca1_overlap"] > row["ca1_other"]
    ]
    assert completed
    missed = [row for row in result["cues"] if row not in completed]
    assert missed
