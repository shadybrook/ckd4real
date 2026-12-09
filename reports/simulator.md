# Spiking simulator

This result is from the simulation, not from a brain. A simulation can show that a write strategy works inside this model. It does not show that the strategy works in a real brain. The simulation is for debugging the software, comparing write strategies with each other, and checking whether the model is close enough to real recordings for that comparison to mean something. Real validation needs closed-loop animal work or clinical stimulation studies with ethics approval.

The network is a leaky integrate-and-fire CA3 circuit in Brian2. Excitatory cells are 80% of the population. Memories are binary patterns whose existing excitatory synapses are raised together (a clamped Hebbian imprint). Recall is a 0.8 nA model current into half of one pattern for 80 ms, then a free run. Currents are model nanoamperes, not clinical stimulation.

A 400-neuron weight sweep fixed the potentiated-drive product near 1.5 nA (about 80 pA per spike when a cell has about 19 potentiated inputs). `depol_mV` scales that product. At 1,000 neurons the selective regime used here is `depol_mV` 28 and 10% connection probability.

## Scale profile

| neurons | synapses | build_sec | rss_mb | recall_margin | profile_elapsed_sec | profile_spikes |
| --- | --- | --- | --- | --- | --- | --- |
| 1000 | 99910 | 0.840 | 206.145 | 0.365 | 0.087 | 268 |
| 10000 | 10598995 | 21.766 | 865.031 | 0.882 | 0.254 | 2388 |

Recall margin is target-pattern overlap minus the best other pattern. Positive means the cued pattern won. At 1,000 neurons the mean margin is 0.365 because one of the three patterns did not complete (overlap 0.212, pattern rate about 1.9 Hz) while the other two did (overlaps 0.605 and 0.941). At 10,000 neurons all three patterns completed, with overlaps about 0.996 and pattern rates about 134 Hz against other-cell rates near 0.2 Hz. That pattern rate is far above the hippocampal rates in the fit report.

## 100,000-neuron smoke

This run is a short integration with spike monitors and Poisson background off, and a synapse cap near 10 million rather than 1,000 synapses per neuron. One thousand synapses per neuron at this size is about 100 million synapses, which is not attempted on this 16 GB machine.

```
{
  "n_neurons": 100000,
  "n_synapses": 9397602,
  "duration_ms": 50,
  "elapsed_sec": 0.3888666450002347,
  "rss_mb": 935.16796875,
  "spike_count": 0,
  "record_spikes": false,
  "source": "simulation",
  "note": "This result is from the simulation, not from a brain. A simulation can show that a write strategy works inside this model. It does not show that the strategy works in a real brain. The simulation is for debugging the software, comparing write strategies with each other, and checking whether the model is close enough to real recordings for that comparison to mean something. Real validation needs closed-loop animal work or clinical stimulation studies with ethics approval.",
  "build_sec": 33.58115643199994,
  "status": "completed"
}
```

The spike count is zero because this smoke had no Poisson background and no injected current, so the membrane stayed at rest. The run shows that a 100,000-neuron network with about 9.4 million synapses can be built (about 34 s) and stepped for 50 ms (about 0.4 s) in under 1 GB. It does not show memory storage at that size.

## Spike-timing side run

A separate 1,000-neuron network, 63,648 excitatory synapses, was clamped on one pattern of 120 cells for 200 ms at 0.35 nA. Spike-timing plasticity raised the mean weight inside that pattern from 0.002 nA to 0.047 nA. Synapses outside the pattern stayed at 0.002 nA. The network fired 2,545 spikes during the clamp. This is a simulation. The synapses changed because the clamped cells fired together. It is not a stimulation protocol for a brain.

## Dentate, CA3, and CA1

A 1,000-neuron stack was run as its own circuit: 100 dentate cells, 800 CA3 cells, and 100 CA1 cells. Only a partial dentate cue (70% of a 30-cell dentate pattern) was injected, at 0.8 nA for 80 ms. Mossy fibers were 360 synapses and the CA3-to-CA1 projection was 462 synapses.

One cue completed both stages. CA3 overlap with the matching pattern was 0.752 against 0.194 for the other pattern (about 17 Hz in the pattern). CA1 overlap was 0.791 against 0 for the other pattern (about 9 Hz). The other dentate cue did not: CA3 stayed near 3 Hz (overlap 0.226 versus 0.128) and CA1 did not spike. So a dentate cue can recruit CA3 and CA1 in this model, and it does not do so for every stored pattern.

Dentate and CA1 here are not the Blue Brain reconstruction. Romani et al., PLOS Biology 2024 (doi:10.1371/journal.pbio.3002861) describe a full rat CA1 of about 456,000 cells. That model was not downloaded or simulated. The paper states that an isolated CA1 does not have substantial background activity without external drive, and discusses theta at 4 to 12 Hz. Those statements are not a fitted firing-rate target for this stack.
