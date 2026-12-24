# Hippocampal BCI simulation

This repository decodes memory-related labels from public human medial-temporal-lobe recordings, checks the same code on a macaque motor-cortex reaching set, and compares write strategies inside simulated networks.

A simulation can show that a write strategy works inside the model. It does not show that the strategy works in a brain. Real validation would need closed-loop animal work or clinical stimulation studies with ethics approval. Reports repeat this limit and say whether a number came from a recording or from a simulation.

Model currents are nanoamperes inside a Brian2 equation, or dimensionless drives in the binary network. They are not clinical charge, pulse-width, or amplitude settings.

## Layout

- `src/hbc/data` loads NWB files and bins spikes. Event onsets go through MNE annotations.
- `src/hbc/decode` fits logistic regression, LDA, factor analysis, a small GRU, and a Kalman velocity filter.
- `configs/electrodes.yaml` holds Neuralink and Utah numbers that were checked against the cited sources. Missing numbers stay null. The hippocampal array is marked as a model.
- `src/hbc/sim` is the Brian2 CA3 attractor.
- `src/hbc/write/closed_loop.py` is the binary closed-loop write test (projection rule, orthogonal delta-rule update, 64 virtual electrodes).
- `src/hbc/write/spiking.py` runs direct, random, shuffled, dropout, decoder-inversion, and closed-loop current injection on the spiking network.
- `reports/` has the tables and figures.

Factor analysis is the latent baseline. A full Gaussian-process factor analysis is not implemented. The GRU is the small recurrent decoder.

## Data

Opened files are CC-BY-4.0 and need no DANDI account:

- DANDI:000207/0.230530.1822, Zheng et al. 2022, cognitive-boundary memory, full set.
- DANDI:000140/0.220113.0408, MC_Maze_Small, motor cortex.
- Two session files from DANDI:000004/0.220126.1852 (Chandravadia et al. 2020) that contain hippocampal units. The rest of that 6.2 GB set is not downloaded.

Not downloaded: DANDI:000469 (9.8 GB, Sternberg), DANDI:000128 (694 MB, full MC_Maze), and Minxha et al. 2020 (OSF, not NWB). See `reports/datasets.md`.

Downloaded files go in `data/`, which is gitignored.

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt
export PYTHONPATH=src
.venv/bin/python -c "from hbc.data.download import download_all; download_all()"
```

## Run

```bash
export PYTHONPATH=src MPLBACKEND=Agg
.venv/bin/python scripts/run_datasets.py
.venv/bin/python notebooks/01_load_nwb_raster.py
.venv/bin/python scripts/run_decoders.py
.venv/bin/python -c "from hbc.write.closed_loop import default_sweep; import json; from pathlib import Path; Path('outputs').mkdir(exist_ok=True); Path('outputs/closed_loop.json').write_text(json.dumps(default_sweep(trials=100), indent=2))"
.venv/bin/python scripts/run_simulations.py
.venv/bin/pytest
```

The 100,000-neuron step is a short smoke test with a synapse cap. It is not a 1,000-synapses-per-neuron network and not the Blue Brain CA1 reconstruction.

## Electrode sources

- Musk and Neuralink, J Med Internet Res 2019. doi:10.2196/16194
- Neuralink PRIME Study brochure and the 12 April 2024 progress update (1,024 electrodes, 64 threads). Sixteen electrodes per thread is 1024/64 and is marked inferred.
- Hochberg et al., Nature 2006. doi:10.1038/nature04970
- Maynard, Nordhausen, and Normann, Electroencephalography and Clinical Neurophysiology 1997. doi:10.1016/S0013-4694(96)95176-0

The devices those papers describe were used in motor cortex. The hippocampal placement is hypothetical.
