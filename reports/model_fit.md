# Model-to-data fit

This result is from the simulation, not from a brain. A simulation can show that a write strategy works inside this model. It does not show that the strategy works in a real brain. The simulation is for debugging the software, comparing write strategies with each other, and checking whether the model is close enough to real recordings for that comparison to mean something. Real validation needs closed-loop animal work or clinical stimulation studies with ethics approval.

Real reference: subject P15HMH session sub-P15HMH_ses-20070901_obj-bdd49u_ecephys+image, hippocampal units only, 500 ms after recognition onset. Source: real recordings. Median rate 3.360 Hz, mean ISI CV 0.7690676392498963, pairwise correlation 0.07816962712845758, Treves-Rolls sparsity 0.5060980898586835.

The grid is a 400-neuron CA3 at three drive levels, three background rates, and three inhibitory scales. Distance is the mean relative error on median rate, ISI CV, pairwise correlation, and sparsity. Recall margin is reported beside the distance because the best statistical match is not assumed to store memories.

| depol_mV | bg_rate_hz | inhib_scale | distance | median_rate_hz | mean_isi_cv | mean_pairwise_corr | mean_sparsity | recall_margin |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 18.000 | 10.000 | 0.500 | 0.422 | 2.500 |  | 0.046 | 0.202 | -0.044 |
| 18.000 | 10.000 | 1.000 | 0.435 | 2.500 |  | 0.044 | 0.190 | -0.079 |
| 18.000 | 10.000 | 2.000 | 0.442 | 2.500 |  | 0.044 | 0.180 | -0.054 |
| 18.000 | 40.000 | 0.500 | 0.980 | 0.000 |  |  | 0.020 | -0.046 |
| 18.000 | 40.000 | 1.000 | 0.980 | 0.000 |  |  | 0.020 | -0.051 |
| 18.000 | 40.000 | 2.000 | 0.980 | 0.000 |  |  | 0.020 | -0.051 |
| 18.000 | 120.000 | 0.500 | 1.000 | 0.000 |  |  |  | 0.000 |
| 18.000 | 120.000 | 1.000 | 1.000 | 0.000 |  |  |  | 0.000 |
| 18.000 | 120.000 | 2.000 | 1.000 | 0.000 |  |  |  | 0.000 |
| 28.000 | 10.000 | 0.500 | 0.276 | 2.500 | 0.708 | 0.063 | 0.216 | 0.798 |
| 28.000 | 10.000 | 1.000 | 0.430 | 2.500 |  | 0.045 | 0.192 | 0.808 |
| 28.000 | 10.000 | 2.000 | 0.473 | 2.500 |  | 0.039 | 0.170 | -0.050 |
| 28.000 | 40.000 | 0.500 | 0.980 | 0.000 |  |  | 0.020 | 0.849 |
| 28.000 | 40.000 | 1.000 | 0.980 | 0.000 |  |  | 0.020 | 0.852 |
| 28.000 | 40.000 | 2.000 | 0.980 | 0.000 |  |  | 0.020 | -0.051 |
| 28.000 | 120.000 | 0.500 | 1.000 | 0.000 |  |  |  | 0.855 |
| 28.000 | 120.000 | 1.000 | 1.000 | 0.000 |  |  |  | 0.852 |
| 28.000 | 120.000 | 2.000 | 1.000 | 0.000 |  |  |  | 0.424 |
| 35.000 | 10.000 | 0.500 | 0.685 | 2.500 | 0.082 | 0.167 | 0.269 | -0.010 |
| 35.000 | 10.000 | 1.000 | 0.494 | 2.500 | 0.925 | 0.006 | 0.199 | 0.843 |
| 35.000 | 10.000 | 2.000 | 0.518 | 2.500 |  | 0.029 | 0.165 | 0.841 |
| 35.000 | 40.000 | 0.500 | 0.980 | 0.000 |  |  | 0.020 | -0.002 |
| 35.000 | 40.000 | 1.000 | 0.980 | 0.000 |  |  | 0.020 | 0.859 |
| 35.000 | 40.000 | 2.000 | 0.980 | 0.000 |  |  | 0.020 | 0.851 |
| 35.000 | 120.000 | 0.500 | 1.000 | 0.000 |  |  |  | 0.003 |
| 35.000 | 120.000 | 1.000 | 1.000 | 0.000 |  |  |  | 0.860 |
| 35.000 | 120.000 | 2.000 | 1.000 | 0.000 |  |  |  | 0.851 |

Lowest distance: depol 28.0, background 10.0 Hz, inhib scale 0.5, distance 0.276, recall margin 0.798.

The closest point also recalls (margin 0.798). Its median rate, 2.5 Hz, is near the real 3.36 Hz, its ISI CV is 0.71 against 0.77, and its pairwise correlation is 0.063 against 0.078. The clear miss is sparsity: 0.22 in the model against 0.51 in the recognition windows. Empty cells in the table are statistics that could not be estimated because too few spikes fell inside the chunks. During a successful cue, pattern cells in the 10,000-neuron network still run near 134 Hz, which these summary rows, taken without a cue, do not show. The model can sit near the real median rate and still be a poor description of a recalled pattern.

## Virtual electrodes versus the real neuron curve

Pattern identity was decoded from virtual-electrode counts after a cued recall. The curve subsamples electrodes. It is a simulation. The real-data curve is in the decoder report. They should not be read as the same experiment: the simulation has three known patterns and a planted attractor.

| n_neurons | mean_accuracy | chance |
| --- | --- | --- |
| 2 | 0.608 | 0.333 |
| 5 | 0.879 | 0.333 |
| 10 | 0.923 | 0.333 |
| 20 | 0.963 | 0.333 |
| 40 | 0.961 | 0.333 |
| 1024 | 0.958 | 0.333 |

Coverage: {"n_neurons": 1000, "n_electrodes": 1024, "neurons_seen_by_at_least_one": 966, "electrodes_with_a_neuron": 917, "mean_neurons_per_electrode": 2.4560546875, "source": "simulation", "recording_radius_um": 80, "spike_miss_probability": 0.5}

Figure: `reports/figures/virtual_decoder_curve.png`.
