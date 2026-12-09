"""Load one recognition-memory NWB file and plot rasters aligned to stimulus onset."""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from hbc.data.binning import annotations_from_events
from hbc.data.nwb_load import hippocampal_mask, load_session


def main() -> Path:
    path = ROOT / "data" / "dandi" / "000004" / "sub-P15HMH_ses-20070901_obj-bdd49u_ecephys+image.nwb"
    session = load_session(path)
    trials = session.trials
    recog = trials["stim_phase"].astype(str).str.lower().str.contains("recog")
    onsets = trials.loc[recog, "stim_on_time"].to_numpy(dtype=float)[:40]
    annotations = annotations_from_events(onsets, np.full(len(onsets), 1.0), ["recog"] * len(onsets))
    hipp = np.flatnonzero(hippocampal_mask(session.regions))
    others = np.flatnonzero(~hippocampal_mask(session.regions))
    chosen = list(hipp[:4]) + list(others[:2])
    chosen = chosen[:6]
    fig, axes = plt.subplots(len(chosen), 1, figsize=(8, 8), sharex=True)
    for axis, unit in zip(axes, chosen):
        times = session.spike_times[unit]
        for row, onset in enumerate(np.asarray(annotations.onset)):
            in_window = times[(times >= onset - 0.2) & (times < onset + 0.8)] - onset
            axis.scatter(in_window, np.full(len(in_window), row), s=2, c="black", linewidths=0)
        axis.axvline(0.0, color="tab:red", lw=0.8)
        axis.set_ylabel(f"u{unit}\n{session.regions[unit][:12]}", fontsize=7)
    axes[-1].set_xlabel("Time from stimulus onset (s)")
    fig.suptitle(f"Real recording {session.subject} session {session.session_id}: recognition rasters")
    fig.tight_layout()
    out = ROOT / "reports" / "figures" / "raster_recognition.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=120)
    plt.close(fig)
    print(out)
    return out


if __name__ == "__main__":
    main()
