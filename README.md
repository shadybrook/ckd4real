# ckd4real

Hippocampal BCI write-test simulation: can a virtual electrode array, driven in closed
loop, write a new memory into a toy attractor network, and what limits it?

All results are from simulation only. See
[`docs/hippocampal_write_sim_report.md`](docs/hippocampal_write_sim_report.md) for the
results, the literature context, the realism gaps and the next steps.

```bash
pip install -r requirements.txt
cd sim
python closed_loop_write.py   # the original plan's closed-loop write test
python run_v2.py              # version 2 experiments -> ../results/
python plot_v2.py             # ../results/summary.png
python -m pytest -q
```
