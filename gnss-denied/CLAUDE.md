# GNSS-denied navigation: notes for Claude sessions

Start with `README.md` (what exists, every round and its result) and `../research/LOG.md` (open questions, queue, where to resume).

## Hard limits

- Never change `results/gauntlet/` (exam flights and lock), `sim/s0/evaluate_gauntlet.py`, `sim/s0/compare_gauntlet.py` or the promotion rule. Changes to them are the owner's decision. `sim/s0/test_lock.py` must pass before and after your work.
- Develop on dev sites and on random sites with set `wave` (`data/random_sites.json`). Test sites are scored once per finished candidate. `sealed` sites are never fetched or flown.
- A new champion comes only through the locked rule, or by the owner's explicit decision, recorded in the README.
- Report failures as failures. Prove a fix in the situation that showed the problem before calling it a fix.
- The repository is public.

## Research

Every session reads `../research/` first and adds new findings there, never into the exam. Files are the owner's Claude Docs as exported on 2026-12-23; where they differ from the code or README, the newer one counts.

| File | What it is |
|---|---|
| `LOG.md` | The project's working log: results, decisions, experiment queue, where to resume |
| `frontier-2026-12-23.md` | Ten ranked upgrades with first experiments, measured numbers of other systems, real-flight datasets. Links marked [E] were read as search excerpts only: check before quoting |
| `code-review-vs-state-of-the-art.md` | Independent review of the code, 14 ranked findings; top one (slow-drift wrong fixes) confirmed on dev logs, still open |
| `sim-realism-plan.md` | Realism factors R1-R6, upgrades U1-U6 and the wave 2 brief |
| `from-scratch-stack-plan.md` | What to write ourselves, what to keep, licences and patents, build order |
| `gnss-research-log.md` | Hourly literature log: wrong-match probability, map accuracy specs, correlated errors, S1 mark design |
| `integrity-standards.md` | How aviation proves integrity, relevant standards, ranked gaps in our protection level |
| `learned-matchers.md` | Learned matchers as a third opinion: published results, licences, a first experiment |
| `odometry-between-fixes.md` | Odometry options between map fixes; laser-range-aided VIO recommended |
| `cooperative-localization.md` | Sharing fixes between drones safely; design sketch only |
| `public-benchmarks.md` | Public real-flight datasets and how to run on them |
| `test-run-review.md` | Review of the runs of 2026-12-22 |

Already overtaken since they were written: wave 1 is complete (195 random sites, not 38) and its hang is fixed; `method-mht` and `method-seq` are pushed; PX4 follows our filter (median 0.5 m apart); S1 has a control that fails.
