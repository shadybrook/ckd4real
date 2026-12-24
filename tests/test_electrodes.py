from hbc.electrodes.geometry import load_config, place_array, validate_config


def test_sourced_counts_match_the_config():
    config = load_config()
    validate_config(config)
    research = config["neuralink_research_2019"]
    assert research["threads_max"] * research["electrodes_per_thread"] == 3072
    assert research["insertion_depth_mm"] is None
    assert research["can_stimulate"] is False
    n1 = config["neuralink_n1"]
    assert n1["electrodes_per_thread_status"] == "inferred"
    assert n1["spacing_um"] is None
    hochberg = config["utah_braingate_hochberg2006"]
    assert hochberg["recording_channels"] == 96
    assert hochberg["length_mm"] == 1
    assert hochberg["spacing_um"] == 400
    maynard = config["utah_uiea_maynard1997"]
    assert maynard["needle_length_mm"] == 1.2
    assert maynard["spacing_um"] is None
    hypo = config["hypothetical_hippocampal_array"]
    assert hypo["model_only"] is True
    assert hypo["electrodes"] == 64 * 16


def test_hypothetical_array_has_a_stim_subset():
    positions, stim = place_array()
    assert len(positions) == 1024
    assert stim.any()
    assert not stim.all()
    assert positions.shape == (1024, 3)
