# Hippocampal BCI write simulation: version 2 report

Companion to *Hippocampal BCI Simulation Plan: Memory Decoding and Write Testing*. That
plan's section 11 gives a closed-loop write-test script. This report reruns it, audits
where it is idealised, replaces those idealisations one at a time, and places the result
against published work.

> **Every number in this report comes from a simulation of a toy network, not from a
> brain.** A simulation can only show that a write strategy works inside the model. It is
> useful for debugging software, comparing strategies, and finding which hardware limits
> matter. Real validation needs closed-loop animal work or clinical studies with ethics
> approval.

![Summary figure](../results/summary.png)

## 1. What is in the repository

| Path | What it is |
|---|---|
| `sim/closed_loop_write.py` | The section 11 script from the plan, unchanged except for restored indentation. |
| `sim/hippowrite.py` | Version 2 library: the same model with each idealisation made switchable. |
| `sim/run_v2.py` | All experiments in this report; writes tables to `results/`. |
| `sim/plot_v2.py` | Builds `results/summary.png` from the result files. |
| `sim/test_hippowrite.py` | Sanity tests (storage, update rules, controls, reproducibility). |
| `results/` | Tables (`*.md`), raw numbers (`*.json`) and run logs for every experiment. |

How to run (Python 3.10 or newer; numpy only for the simulator):

```bash
pip install -r requirements.txt
cd sim
python closed_loop_write.py          # the plan's script, about 2 minutes
python run_v2.py                     # all v2 experiments, 100 trials each, about 15 minutes on 4 cores
python run_v2.py rules recipe -t 40  # a subset with fewer trials
python plot_v2.py
python -m pytest -q
```

Within one experiment, every setting uses the same random seed, so they all see
identical old memories, targets and electrode layouts. This makes the comparisons
paired. With 100 trials, the standard error of a recall rate near 0.5 is about 0.05,
so treat differences smaller than about 0.15 as noise.

## 2. The model, briefly

- **Network.** 400 binary (+1/-1) neurons placed in a unit square, with recurrent
  weights `W`. Six old memories are stored with the projection (pseudoinverse) rule.
  Memories are spatially smooth patterns: random Gaussian blobs thresholded at the
  median. The length scale `ls` sets how smooth they are.
- **Array.** 64 electrodes on a grid. Each electrode reaches nearby neurons with a
  Gaussian falloff. It records the average of a random 30% of the neurons near it, and
  stimulates everything within reach.
- **Closed loop.** Over 12 cycles, each electrode compares its recorded average with
  the target's local average and integrates the error into its stimulation command.
  Realism settings, all off by default:
  - readout noise;
  - a delay, so the controller acts on stale readings;
  - blanking, where a reading is lost;
  - stimulation artifact, which leaks into the recording.
- **Write.** 20 stimulation episodes ("pairings"). A plasticity rule turns the states
  they produce into a change in `W`.
- **Metrics.** Each is a fraction between 0 and 1:
  - *new*: the new memory is recalled from a cue with 30% of neurons flipped, reaching
    an overlap above 0.9.
  - *old*: the six old memories are still recalled.
  - *ctrl*: write a different pattern, then test for the intended one. This should be 0.
  - *no-stim*: the same procedure with stimulation off. This should be 0.
  - *fid*: the true overlap between the stimulated state and the target.
  - *fid seen*: the device's own estimate of that overlap, from its electrodes.
  - *capture*: the fraction of random starting states that fall into the new memory,
    a measure of runaway or basin hogging.

## 3. Reproducing the plan's script

`python sim/closed_loop_write.py` (seed 12, 100 trials) gives:

```
baseline (ideal loop)              new 0.70 (+/-0.05) | old 1.00 | ctrl 0.00 | fid 0.88
readout noise 0.3                  new 0.60 (+/-0.05) | old 1.00 | ctrl 0.00 | fid 0.87
readout noise 0.6                  new 0.54 (+/-0.05) | old 1.00 | ctrl 0.00 | fid 0.83
readout noise 1.0                  new 0.32 (+/-0.05) | old 1.00 | ctrl 0.00 | fid 0.75
delay 1 cycles                     new 0.68 (+/-0.05) | old 1.00 | ctrl 0.00 | fid 0.89
delay 2 cycles                     new 0.58 (+/-0.05) | old 1.00 | ctrl 0.00 | fid 0.89
delay 4 cycles                     new 0.55 (+/-0.05) | old 1.00 | ctrl 0.00 | fid 0.88
blanking prob 0.3                  new 0.66 (+/-0.05) | old 1.00 | ctrl 0.02 | fid 0.87
blanking prob 0.6                  new 0.57 (+/-0.05) | old 0.99 | ctrl 0.01 | fid 0.86
stim artifact 0.5                  new 0.33 (+/-0.05) | old 1.00 | ctrl 0.00 | fid 0.81
stim artifact 1.0                  new 0.11 (+/-0.03) | old 1.00 | ctrl 0.00 | fid 0.75
stim artifact 2.0                  new 0.00 (+/-0.00) | old 0.99 | ctrl 0.00 | fid 0.62
```

The v2 rerun with independent seeds (`results/repro.md`) agrees within noise. Its
baseline is 0.60 ± 0.05 against 0.70 here. The ranking is clear:

- **Stimulation artifact** is the most damaging realism factor.
- **Readout noise** comes next.
- **Delay and blanking** matter little in this model.

## 4. Audit: where the plan's script is idealised

| # | Idealisation | Why it matters | v2 switch |
|---|---|---|---|
| 1 | The learning gate checks the **true** overlap of all 400 neurons with the target. | A device sees only its electrodes. | `gate="observed"`: correlation between an artifact-free post-stimulation readout and the target's electrode-level image. |
| 2 | The write rule needs the **old memories' subspace** (oracle knowledge) and changes weights globally. | No synapse knows the old memories, and no electrode sets weights. | `rule="local_delta"`: each synapse changes by (post activity − post recurrent input) × pre activity. Also `rule="hebb"` and `always_on`. |
| 3 | The artifact is a known function of the command, but is never cancelled. | Template subtraction is standard practice, so the plan's artifact sweep is pessimistic for a real system. | `artifact_cancel`: the fraction removed. |
| 4 | No electrode failures. | Chronic arrays lose channels. | `dead_frac`. |
| 5 | Only one write, and no stimulation-off or unstructured-target control. | The plan asks for these controls. | `n_writes`, `nostim`, `target="random"`. |
| 6 | Learning rate 0.5, untested. | See section 5.3. | `lr`. |
| 7 | The plan's comment says the orthogonal update "cannot overwrite" old memories. | Zeroing the diagonal afterwards leaks a little, up to about 4% of the recurrent input that holds an old memory in place. Harmless in practice. | Covered by a test. |

## 5. Results (all simulation, 100 trials per setting)

Full tables are in `results/*.md`. The headline rows follow.

### 5.1 Controls are clean (`results/controls.md`)

The wrong-pattern control scored at most 0.01 and no stimulation scored 0.00 in
every setting. **Unstructured random targets were never written** (0.00), because
the array reached a fidelity of only 0.14 on them. Together these show the writes are
specific to the target, and that a coarse array can only write spatially smooth patterns.
This mirrors the human prosthesis work, where random stimulation did not improve
memory but model-derived patterns did (Hampson et al. 2018).

### 5.2 Array density, with reach matched to spacing, is the strongest lever (`results/loop.md`)

| electrodes | smoothness `ls` | open loop | closed loop |
|---|---|---|---|
| 16 | 0.30 | 0.02 | 0.18 |
| 64 | 0.30 | 0.20 | 0.60 |
| 256 | 0.30 | 0.92 | 0.98 |
| 64 | 0.15 (finer) | 0.00 | 0.08 |
| 256 | 0.15 (finer) | 0.67 | 0.86 |

Closed loop beats open loop everywhere. Earlier iterations found that 256 electrodes
did not beat 64, but that was because reach was held fixed. Once each electrode's reach
shrinks with spacing (`radius = 0.8 / sqrt(n_elec)`), density pays off strongly.

### 5.3 The plasticity-rule ladder (`results/rules.md`, `results/rules_realistic.md`)

The "realistic" loop has these settings:

- readout noise 0.3;
- a 1-cycle delay;
- 30% blanking;
- an artifact of 1.0, with 80% of it cancelled.

| rule | gate | ideal: new / old | realistic: new / old |
|---|---|---|---|
| plan: oracle orthogonal, lr 0.5 | oracle | 0.60 / 1.00 | 0.34 / 1.00 |
| oracle orthogonal, lr 0.2 | observed | 0.95 / 1.00 | 0.67 / 1.00 |
| **local delta, lr 0.1** | observed | **0.99 / 0.96** | **0.89 / 0.96** |
| local delta, lr 0.05 | observed | 0.71 / 1.00 | 0.23 / 1.00 |
| local delta + 2 replays per pairing | observed | 0.98 / 0.98 | 0.74 / 0.98 |
| local delta + 5 replays per pairing | observed | 0.94 / 0.98 | 0.50 / 0.99 |
| Hebbian | observed | 0.89 / **0.63** (capture 0.74) | 0.57 / 0.65 |
| local delta, always on (ungated) | none | 0.99 / 0.89 (capture 0.15) | 1.00 / 0.89 |

What this shows:

1. **The plan's learning rate was too high.** With a step of 0.5, the last few noisy
   states dominate. A step of 0.2 averages over pairings and lifts the write from
   0.60 to 0.95.
2. **A synapse-local rule works, and works better through a realistic loop.** The local
   delta rule needs only pre activity, post activity and the post neuron's recurrent
   input. That is a dendritic prediction error, a mechanism with experimental and
   theoretical support (Urbanczik & Senn 2014). It writes 0.89 through the realistic
   loop, against 0.34 for the plan's rule. The reason is that it learns *online*: each
   pairing partly stores the pattern, so the network helps complete the target on the
   next pairing (fidelity 0.86 against 0.80). Its cost is interference with old
   memories, which drop to 0.96.
3. **Replay protects old memories but competes with the new one.** Spontaneous
   reactivation settles into old attractors and re-consolidates them. This is a local,
   oracle-free stand-in for sleep replay (complementary learning systems; McClelland,
   McNaughton & O'Reilly 1995). More replay means old memories hold better but the new
   write weakens.
4. **Plain Hebbian learning creates a runaway attractor.** The new pattern captures 74%
   of random starting states and old memories fall to 0.63. This is the simulation's
   analogue of the plan's "runaway excitation" side effect.
5. **Always-on plasticity**, where the tissue learns from everything including the
   transient states early in each episode, still writes the memory. However, it costs
   11% of old memories and grows the new basin. A plasticity gate is useful, but see 5.4.

### 5.4 The device cannot tell whether it succeeded (`results/gate.md`, `results/dropout.md`)

The device's own fidelity estimate ("fid seen") stays high whatever the true fidelity:

| condition | true fidelity | fidelity seen by device |
|---|---|---|
| 64 electrodes, ideal | 0.88 | 0.97 |
| 75% of electrodes dead | 0.61 | 0.95 |
| unstructured random target | 0.14 | 0.30 |

Each electrode averages over a neighbourhood, so neuron-level errors inside it are
invisible. A dead electrode removes its area from the comparison altogether. As a
result, for smooth targets, a gate based on what the device sees never rejected an
episode at any threshold from 0.3 to 0.8. It rejected episodes only for unstructured
targets, which the array cannot express at all. Neither did the plan's oracle gate, so the gate did nothing
in either version. This is a real design problem: **an array that averages over
neighbourhoods cannot verify its own writes.**

### 5.5 Hardware tolerances (`results/artifact.md`, `results/dropout.md`)

- **Artifact.** To recover artifact-free performance, the system must cancel about 90%
  of an artifact as large as the signal (1.0), or about 95% of one twice as large (2.0).
  In other words, the residual artifact must be at most about 0.1 of the signal.
- **Electrode loss.** At 64 electrodes, losing 25% of them drops the write rate from
  0.60 to 0.17, and losing 50% drops it to 0.05.

### 5.6 Best realistic recipe (`results/recipe.md`)

All settings use the realistic loop.

| array | dead | plan rule | local delta + replay 2 |
|---|---|---|---|
| 64 | 0% | 0.34 | 0.74 (old 0.98) |
| 64 | 25% | 0.13 | 0.41 (old 0.99) |
| 256 | 0% | 0.96 | **1.00** (old 0.97) |
| 256 | 25% | 0.63 | **0.99** (old 0.98) |

A dense array combined with a local online rule is robust to noise, delay, blanking,
residual artifact and the loss of a quarter of its electrodes. Controls stay at 0.

### 5.7 The next wall: writing several memories in sequence (`results/sequential.md`)

| procedure | writes | all new | first write still recalled | old |
|---|---|---|---|---|
| plan rule | 6 | 0.57 | 0.40 | 0.99 |
| local + replay | 3 | 0.65 | 0.33 | 0.92 |
| local + replay | 6 | 0.40 | **0.05** | 0.86 |

The local rule overwrites earlier writes, which is catastrophic forgetting. Replay
protects memories the network already has. It does not protect a recent write, because
spontaneous reactivation rarely lands in the newest, smallest basin.

## 6. Where this sits in the field

All figures below were checked against the cited sources.

| Line of work | What was shown | How it relates to this simulation |
|---|---|---|
| **MIMO hippocampal prosthesis** (Berger, Hampson, Deadwyler; human study: Hampson et al. 2018, *J Neural Eng* 15:036014) | A nonlinear multi-input, multi-output model predicted CA1 firing from CA3. Stimulating CA1 with the predicted pattern improved delayed match-to-sample memory by 37% and delayed recognition by 35% in epilepsy patients. Random stimulation did not help. | Closest real-world analogue of the closed-loop "read then write" idea. It enhances encoding of memories the person is forming anyway; it does not author new ones. It uses single units, not neighbourhood averages, which is the gap section 5.4 exposes. |
| **Memory decoding model, static patterns** (Roeder et al. 2024, *Front Comput Neurosci* 18:1263311) | Stimulation with category-specific patterns changed performance significantly in 22.4% of patient and category combinations, with increases outnumbering decreases by about 2 to 1. Among memory-impaired patients stimulated bilaterally: 37.9%, and more than 4 to 1. | Effects in humans are real but modest and mixed, and depend on the patient. |
| **Hippocampal and entorhinal DBS** (Jacobs et al. 2016, *Neuron* 92:983) | 50 Hz stimulation during encoding *impaired* memory: by 8% in the hippocampus and 9% in the entorhinal region. | Unpatterned stimulation is closer to this simulation's "random target" or "Hebbian runaway" cases: it disrupts more than it writes. |
| **Theta-burst microstimulation** (Titiz et al. 2017, *eLife* 6:e29515) | Low-current theta-burst microstimulation of the right entorhinal area through 100 µm microwires improved memory specificity. | The theta-burst pattern is chosen because it induces LTP. This is the closest real counterpart to a "stimulation-gated plasticity" signal, but it targets the input pathway, not a pattern. |
| **Closed-loop stimulation** (Ezzyat et al. 2018, *Nat Commun* 9:365) | A classifier detected poor encoding states, and stimulation of lateral temporal cortex then raised the odds of recall by a factor of 1.18 (relative recall +15%) in 25 patients. | Closed loop beats open loop in practice, as in section 5.2, but the "write" there is a state nudge, not pattern stimulation. |
| **Engram implantation** (Ramirez et al. 2013, *Science* 341:387) | A false fear memory was created in mice by optogenetically reactivating dentate gyrus engram cells during fear conditioning. | Proof that writing is possible with **cell-level** access (genetic tagging plus light). Electrodes do not have that access. |
| **Device geometry** (Neuralink PRIME update 2024; Musk & Neuralink 2019, *JMIR* 21:e16194) | N1: 1,024 electrodes on 64 threads (16 per thread). 2019 prototype: up to 3,072 electrodes on 96 threads (32 per thread). The Utah array, used by BrainGate, has 96 electrodes on a 4 × 4 mm grid. | Both are motor-cortex devices. A hippocampal array of this kind is hypothetical, as the plan already says. Section 5.2 suggests density matters more than anything else. |

**Where this project lies.** It is a computational testbed, upstream of all the work
above. Within the model it now shows:

- a write that is specific (clean controls);
- a plasticity rule that is local, not oracle;
- robustness to realistic loop imperfections, given a dense array.

The open problems it exposes match the gaps in the field:

- writes cannot be verified with neighbourhood-level readout;
- sequential writes interfere with each other;
- whether real tissue implements anything like the local delta rule when stimulated.

Nobody has written an arbitrary new memory into a human brain. The human results so far
are modest enhancements of naturally formed memories.

## 7. Remaining realism gaps (state these in any report)

1. **Binary units, no time.** No spikes, no spike-timing plasticity, no oscillations.
   Plasticity is a rate-level abstraction.
2. **The write is still a weight update the tissue performs on the device's behalf.**
   The local delta rule is plausible but assumed. Electrodes cannot set weights, and
   whether stimulation-evoked activity drives this rule in hippocampus is untested.
3. **The plasticity gate is free.** Gating, when used, assumes the device can switch
   plasticity on, for example with theta-burst timing or neuromodulation. Section 5.4
   shows the device cannot currently decide *when* to.
4. **A 2D sheet with smooth patterns.** Real CA3 codes are sparse and not topographic.
   Smoothness is what makes the array able to write them at all (see 5.1). If real
   memories are not spatially smooth at electrode scale, this approach fails. That is the
   biggest validity question, and only real data (plan Phase 1 and Phase 4) can answer it.
5. **400 neurons, 6 memories.** No dentate gyrus, no CA1 readout, no scaling study.

## 8. Recommended next steps, most valuable first

1. **Write verification.** Add a probe phase after each write: stimulate a partial cue
   and read whether the network completes it. Compare neighbourhood-average readout with
   single-unit readout, as in the MIMO work. This tackles section 5.4 directly and is
   needed before any gate or stopping rule can mean anything.
2. **Device-driven rehearsal for sequential writes.** The device knows what it wrote
   earlier, so it can re-stimulate those targets in between new pairings. This replaces
   spontaneous replay, which fails on new memories (section 5.7). Measure write capacity.
3. **Real data (plan Phase 1 and Phase 4).** DANDI is reachable from this environment.
   Candidates include 000004 (human MTL single neurons, recognition memory), 000469
   (Sternberg working memory) and 000673 (hippocampal working memory). Build the
   decoder, then test whether real hippocampal population patterns are spatially smooth
   at electrode scale. That single fact decides whether section 5's results can transfer.
4. **A spiking version** (Brian2, plan Phase 3): leaky integrate-and-fire CA3 with STDP
   and theta-burst stimulation. Check whether the local delta result survives when the
   rule must emerge from spike timing.
5. **A MIMO baseline** in the simulator, so attractor-targeted writing can be compared
   against the method the field has actually demonstrated.

## Appendix: the core of the v2 write (from `sim/hippowrite.py`)

```python
def local_update(W, s, rule, lr):
    """Synapse-local rules: post error (or post activity) times pre activity."""
    n = len(s)
    if rule == "local_delta":
        W = W + lr * np.outer(s - W @ s, s) / n
    elif rule == "hebb":
        W = W + lr * np.outer(s, s) / n
    np.fill_diagonal(W, 0)
    return W


def replay(W, rng, k, lr):
    """Spontaneous reactivation: settle from noise and consolidate whatever state is reached."""
    for _ in range(k):
        s = settle(W, rng.choice([-1, 1], W.shape[0]))
        W = local_update(W, s, "local_delta", lr)
    return W

# In write(): for local rules each pairing stimulates the *current* network,
# the device decides from its own electrodes whether to gate plasticity on,
# and the update is applied immediately (online), followed by optional replay.
for _ in range(wc.n_pairings):
    s, fid_seen, cycles = stimulate(W, R, tgt, rng, loop, keep_cycles=wc.always_on)
    if abs(fid_seen) > wc.gate_thresh:
        W = local_update(W, s, wc.rule, wc.lr)
        if wc.replay:
            W = replay(W, rng, wc.replay, wc.lr_replay)
```

The full plan script is `sim/closed_loop_write.py`, and the full v2 library is
`sim/hippowrite.py`.
