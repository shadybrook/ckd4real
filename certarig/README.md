# CertaRig

Local, single-user board test workbench. The included data is simulated. **No physical device has been connected or validated.** A passing control means the test detected the expected problem, not that the rail or board is safe.

## Start

Install Node 22.12+ with npm, [uv](https://docs.astral.sh/uv/) and ngspice (tested with 47) on PATH. From `certarig/` run:

```sh
npm start
```

Open http://127.0.0.1:8765. This installs locked JS dependencies, builds the frontend, and runs one local FastAPI server using uv's Python environment (Python 3.11+). First install requires network access. Once installed, `uv run --offline uvicorn server:app --port 8765` reuses the build. Stop with Ctrl+C. Do not expose this unauthenticated workbench to a network or run multiple workers against the same database.

## Try a run

1. Choose **Board C → Fresh ngspice → Run suite**. Each scenario launches a new local solver process. The UI plays its output in slow motion once per checked rail; scoring uses every original sample. **Replay** instead checks a compact recording without invoking ngspice. A missing solver never triggers an automatic fallback.
2. For a deliberate failure, choose Thermal logger, open **Custom test**, change the upper bound to `24`, preview it and run the test. The synthetic peak is 24.3 °C at 700 ms. Custom checks always expect values inside the specified limits.
3. Switch to **Simulated device**, connect and start a run. The bridge sends recorded samples in paced batches. Timestamps are recording time, not wall-clock time. Stop cancels a run; disconnect interrupts it. A completed run may contain failures. A partial run is never a complete verdict.
4. Open **Run history** after a reload. Export JSON or CSV from the selected report. To compare revisions, import a copy with a new ID and revision, keep the board name and channel IDs/units, and run identical cases, expectations, thresholds and windows. Only matching completed runs are offered.

Imported profiles and reports stay in `history.sqlite` (override with `CERTARIG_DB`). Reports include source, profile digest, evidence metadata, selected checks and extrema. Retain original profiles with reports: samples are not duplicated in each report. Never replace a profile in place under a previously used ID.

## What is simulated

- **Board C** is the 2–6S design from `hw/board-c/cad/QFC-C.kicad_pcb`. The `bec_6s.py` subset covers 4S load step, low 2S input and a 35 V surge at 6S. The source's `Bsag` polarity raises the bus during the load event; these are **not** validated sag tests. The model omits D2 drop and realistic LDO input loading. The input screen is not a component rating.
- **Board B** is the proposed 1S design from `one_s_power.py`, not Rev B. The diagram shows functional blocks in arbitrary positions because no PCB was present. The bounce case demonstrates a known ride-through failure. A control marked pass means the excursion was detected. See Profile for illustrative limits.
- **Board A (Rev C)** is the original Quad FC. Its three scenarios use the hash-checked decks that produced the original recordings.

Arrows follow logical power paths, not routed copper or measured current. The animation tracks sample time, not propagation speed. Only the displayed node voltages are solved; highlighting a component does not prove its internal state. No firmware, motors, digital buses or physical boards are exercised.

The shipped decks and profiles require no other checkout. To rebuild them, run `uv run python -B generate_models.py` with the local design-review worktree at commit `3bc8aff` and the Rev C evidence available. Uploaded JSON profiles cannot supply decks or run commands.

## Audit a fresh run

Next to the database, `solves/<run-id>/` stores the profile and report, plus each case's exact netlist, solver log, compressed raw trace, display subset, decisions and SHA-256 manifest. The ID appears in the downloaded JSON. For a completed run, `uv run python spice.py solves/<run-id>` checks hashes and recomputes decisions offline. Hashes detect changes, not authenticity. Incomplete runs are not accepted. Monitor disk usage; evidence is retained locally.

## Profile format

Copy [examples/synthetic.json](examples/synthetic.json) for a minimal working profile. Import JSON only (8 MiB maximum). [domain.py](domain.py) defines the exact schema; unknown fields, duplicate IDs within each collection, invalid references, non-finite values, missing samples and empty windows are rejected. Imports do not execute scripts or open external paths.

- `id`: unique per revision, letters, digits, dash or underscore. `name`, `revision`, `limits`: human-readable strings. `hashes`: source labels mapped to SHA-256 hex digests, or `{}` for synthetic data. User-supplied hashes are provenance claims, not independently verified.
- `width`, `height`: mm. `parts`: `ref`, `value`, `side` (`front` or `back`), center `x`, `y` relative to the top left in front view, and positive `w`, `h` in mm.
- `channels`: ordered `id`, `label`, `unit`, `refs` (array of linked part references).
- `cases`: `id`, `label`, `samples`, `expected`, `checks`. Each row is `[time_ms, channel_1, ...]` in strictly increasing time order. Supply at least two rows.
- Each check specifies `label`, `channel` ID, inclusive `low`, `high`, `start`, `end` (time in ms). `normal` requires all samples inside bounds, `fault` expects an excursion, `loss` expects a drop below the lower limit. A saved check can override the case's `expected` value. For example, in the Rev C control the receiver and GNSS rails should leave their windows while core and IMU should stay in range. No interpolation or duration inference.

## Regenerate Rev C

The app ships with [examples/revc.json](examples/revc.json). To regenerate it, run `uv run python import_rev_c.py` from this directory with `../../rev-c/rework` and its sibling simulation models available. The importer reads the KiCad board directly, checks source hashes, nets and selected pad coordinates, then verifies the nominal, defeated-regulator and sustained-loss recordings against their archived voltage extrema and outcomes before writing the example. No simulation is rerun.

The profile stores a compact subset of the original samples, preserving extrema for the included windows. Replay windows operate only on retained samples. The map shows CAD anchors with approximate pad spans. A part highlight indicates a linked net, not proof that a particular part caused a failure.

## Verify

```sh
npm test
npm run build
npx playwright install chromium --only-shell
npm run browser
```

Backend tests run all nine decks at their original and half maximum time steps. Browser tests start a separate server on port 18765 with a temporary database. They exercise fresh solves, report downloads, reconnection, custom failures and revision comparisons.

## Physical verification still required

The current source in [stream.py](stream.py) only reads recordings. Before adding a physical source, document the device protocol and units, implement a read-only adapter with its own timing and coverage checks, and label its provenance separately. Verify device identity, calibration against an independent reference, stale and malformed frames, unplug/reconnect and incomplete-run handling on the bench. Record device, firmware, instrument and operator details. Do not infer physical qualification from this example.
