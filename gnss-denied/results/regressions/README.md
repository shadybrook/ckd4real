# Failures that are kept

Every world in which a version has failed goes in and stays in. `obstacles.json`: the obstacle layer, 18 worlds at 23:06 UTC on 2026-12-25; `cd avoid; python regress.py` flies them again.

**How to read it:** the list is made of worlds in which today's or an earlier version failed, so most of them fail by selection. A change too small to see saves some of them and loses others (13 of 17 with the version of try 2, 8 of 17 with one that differs in a detail). So a shorter list of failures is not a proof. The rate on new worlds is.
These worlds may be used for looking and tuning. A judged run always takes new ones.
Navigation failures are not in here yet; they stand in the results of each test (`results/next_plot`, `results/vio_loss`, `results/india_*`).
