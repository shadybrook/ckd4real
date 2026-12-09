# ckd4real

Hippocampal BCI write-test simulation: can a virtual electrode array, driven in closed
loop, write a new memory into a toy attractor network, and what limits it? The simulation
is checked against real human hippocampal recordings from DANDI 000004.

See [`docs/hippocampal_write_sim_report.md`](docs/hippocampal_write_sim_report.md) for
the results, the literature context, the realism gaps and the next steps. Every result is
labelled as either simulation or real data.

```bash
pip install -r requirements.txt
cd sim
python closed_loop_write.py   # the original plan's closed-loop write test
python run_v2.py              # version 2 experiments -> ../results/
python run_next.py            # round 2: verification probe, adaptive writing, rehearsal
python plot_v2.py && python plot_next.py
python -m pytest -q
cd ../analysis
python real_data_000004.py --download ~/data/000004   # real data, about 6 GB
```
