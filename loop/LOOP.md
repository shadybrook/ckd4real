# Design-to-fab loop

```
python3 loop/selftest.py && python3 loop/run_checks.py --board a
```

Each iteration:

1. Read `loop/out/<board>/scorecard.json`. Take the first gate that is not PASS. Gate order is the priority order.
2. `BLOCKED_TOOL`: install or enable the tool, with owner approval for installs. `BLOCKED_OWNER`: list the exact line needed in `docs/OWNER_SIGNOFFS.md` and move on to the next gate.
3. `FAIL`: find the root cause, make the smallest design change that fixes it, and re-run the full suite (not only that gate).
4. Add a lesson to `LESSONS.md` and a new check, so the same mistake fails fast next time.
5. Commit with the scorecard line in the message. `loop/history.jsonl` keeps every run.

## Stop rules

- Every gate PASS: the fab package is ready. Stop for the owner's ORDER line. Claude never orders.
- The same gate fails on 3 attempts: write a blocker report in `loop/out/<board>/BLOCKER.md`.
- A fix needs a locked number or rule changed: ask the owner. Never loosen a threshold, ignore a DRC rule, delete a net or shrink a clearance.
- Bench-only questions (EMI, vibration, failsafe, thermal, real motors): add them to the bring-up checklist instead of simulating.
