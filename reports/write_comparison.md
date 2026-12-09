# Write-strategy comparison

This result is from the simulation, not from a brain. A simulation can show that a write strategy works inside this model. It does not show that the strategy works in a real brain. The simulation is for debugging the software, comparing write strategies with each other, and checking whether the model is close enough to real recordings for that comparison to mean something. Real validation needs closed-loop animal work or clinical stimulation studies with ethics approval.

Nothing in this report is evidence that a stimulation pattern would write a memory in a brain.

## Binary network from the supplied closed-loop listing

This section is the numpy model in the plan's code listing: 400 binary neurons, six stored smooth patterns, a projection-rule weight matrix, 64 virtual electrodes, and an orthogonal delta-rule write. The delta rule stands in for plasticity. No electrode sets a synaptic weight by itself. Replacing that update with a plasticity rule driven only by stimulation is still open.

Each condition is 100 trials. `new_recall` is the fraction of trials in which the written pattern is later recalled from a 30% corrupted cue (overlap above 0.9). `old_kept` is the fraction of the six older memories that still recall. `control_recalls_new` writes a different pattern and then asks whether the new pattern appears anyway. A method that does as well on that control as on the real target is not writing. The baseline uses the function's default read noise of 0.1.

| label | new_recall | new_recall_se | old_kept | control_recalls_new | fidelity |
| --- | --- | --- | --- | --- | --- |
| baseline (ideal loop) | 0.700 | 0.046 | 0.998 | 0.000 | 0.879 |
| readout noise 0.3 | 0.570 | 0.050 | 1.000 | 0.000 | 0.870 |
| readout noise 0.6 | 0.530 | 0.050 | 1.000 | 0.000 | 0.831 |
| readout noise 1.0 | 0.290 | 0.045 | 0.997 | 0.000 | 0.751 |
| delay 1 cycles | 0.670 | 0.047 | 1.000 | 0.000 | 0.893 |
| delay 2 cycles | 0.590 | 0.049 | 0.998 | 0.000 | 0.886 |
| delay 4 cycles | 0.540 | 0.050 | 0.998 | 0.000 | 0.883 |
| blanking prob 0.3 | 0.610 | 0.049 | 0.998 | 0.020 | 0.871 |
| blanking prob 0.6 | 0.570 | 0.050 | 0.997 | 0.010 | 0.862 |
| stim artifact 0.5 | 0.310 | 0.046 | 0.997 | 0.000 | 0.808 |
| stim artifact 1.0 | 0.110 | 0.031 | 0.998 | 0.000 | 0.747 |
| stim artifact 2.0 | 0.000 | 0.000 | 0.998 | 0.000 | 0.617 |

On the baseline, new-pattern recall is well above the control, and the control stays near zero, so this orthogonal write is specific inside the model. Old memories stay intact because the update is projected off their subspace. That protection is part of the rule, not a measurement of biological interference. Read noise, delay, and blanking lower new-pattern recall. A stimulation artifact of 2, added into the recording, drops new-pattern recall to zero in this sweep.

## Brian2 CA3, model nanoamperes

1,000 neurons, 99782 synapses, connection probability 0.1. Direct stimulation reached 68 target neurons through 60 stim-capable contacts. Direct settle overlap beats the shuffled-target control: True.

Settle overlap is the match to the target after the model current ends, with no sensory cue. Retrieval is a later partial cue of the original target. Random and shuffled controls use the same current amplitude. Dropout keeps a fraction of the direct contacts. Decoder inversion is a minimum-norm electrode command from a linear map fit on cued virtual recordings. Closed loop pulses electrodes whose residual against the target template is positive.

| strategy | settle_overlap_mean | best_other_mean | margin_mean | retrieval_mean | other_after_mean | mean_rate_hz | n_stimulated_mean | runaway_fraction |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| direct | 0.939 | 0.271 | 0.668 | 0.905 | 0.359 | 19.038 | 68.000 | 0.000 |
| random | 0.166 | 0.161 | 0.005 | 0.939 | 0.927 | 1.144 | 111.000 | 0.000 |
| shuffled_target | 0.141 | 0.180 | -0.039 | 0.930 | 0.925 | 1.262 | 67.000 | 0.000 |
| dropout_half | 0.932 | 0.297 | 0.635 | 0.901 | 0.398 | 19.831 | 34.000 | 0.000 |
| dropout_quarter | 0.936 | 0.291 | 0.645 | 0.906 | 0.364 | 19.450 | 18.000 | 0.000 |
| decoder_inversion | 0.939 | 0.285 | 0.653 | 0.901 | 0.377 | 19.600 | 23.000 | 0.000 |
| closed_loop | 0.931 | 0.298 | 0.633 | 0.905 | 0.364 | 19.781 | 120.000 | 0.000 |

Virtual-array coverage on this run: {"n_neurons": 1000, "n_electrodes": 1024, "neurons_seen_by_at_least_one": 969, "electrodes_with_a_neuron": 921, "mean_neurons_per_electrode": 2.47265625, "source": "simulation", "recording_radius_um": 80, "spike_miss_probability": 0.5}.

Runaway is a mean excitatory rate above 80 Hz in the measurement window. None of these conditions ran away. Interference is `other_after_mean` after a small Hebbian step, compared with the pre-write cue of that other pattern (0.898). Direct stimulation drops that later cue to about 0.36, so the Hebbian step does damage another memory inside the model. Random and shuffled stimulation never ignite the target, and the other memory stays near 0.93.

At this 1,000-neuron size, dropping to a quarter of the direct contacts (about 18 neurons) still settled the target. Electrode removal did not remove the write in the range that was tested. A separate 400-neuron, one-repeat check did show that loss: direct settle overlap 0.854 versus 0.190 at half the contacts and 0.149 at a quarter, with shuffled stimulation at 0.135. Random stimulation stayed near 0.20. Those 400-neuron figures are also from the simulation.

The virtual array at 1,000 neurons puts a neuron on most of the 1,024 contacts (921 contacts see at least one). The "most contacts are empty" regime needs fewer neurons than contacts. Half the spikes are still dropped before the count is used.
