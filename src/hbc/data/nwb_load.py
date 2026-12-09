"""Read spikes, regions, and trials from NWB files.

The human and macaque files do not share a schema. Loaders keep every trial
column and every electrode column, and helpers pick labels by column name.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
from pynwb import NWBHDF5IO


@dataclass
class Session:
    path: str
    identifier: str
    subject: str
    session_id: str
    spike_times: list[np.ndarray]
    regions: list[str]
    trials: pd.DataFrame
    intervals: dict = field(default_factory=dict)
    electrode_columns: list[str] = field(default_factory=list)
    behavior: dict = field(default_factory=dict)
    source: str = "real_recording"

    @property
    def n_units(self) -> int:
        return len(self.spike_times)


def _subject_label(nwb) -> str:
    subject = getattr(nwb, "subject", None)
    if subject is None:
        return "unknown"
    for attr in ("subject_id", "description"):
        value = getattr(subject, attr, None)
        if value:
            return str(value)
    return "unknown"


def _as_float_array(value) -> np.ndarray:
    if value is None:
        return np.zeros(0, dtype=float)
    array = np.asarray(value, dtype=float).ravel()
    array = array[np.isfinite(array)]
    return array


def _spike_times_for_row(units_df: pd.DataFrame, index: int) -> np.ndarray:
    row = units_df.iloc[index]
    for column in ("spike_times", "spike_timestamps"):
        if column in units_df.columns:
            return _as_float_array(row[column])
    return np.zeros(0, dtype=float)


def _region_table(nwb) -> pd.DataFrame | None:
    electrodes = getattr(nwb, "electrodes", None)
    if electrodes is None:
        return None
    try:
        return electrodes.to_dataframe()
    except Exception:
        return None


def _text(value) -> str:
    if isinstance(value, str) and value.strip():
        return value.strip()
    return ""


def _region_from_electrode_cell(raw) -> str:
    if isinstance(raw, pd.DataFrame):
        if "location" in raw.columns and len(raw):
            return _text(raw.iloc[0]["location"])
        return ""
    if isinstance(raw, pd.Series):
        if "location" in raw.index:
            return _text(raw["location"])
        return ""
    return ""


def _unit_regions(units_df: pd.DataFrame, electrodes: pd.DataFrame | None) -> list[str]:
    regions = []
    location_cols = []
    if electrodes is not None:
        location_cols = [
            column
            for column in electrodes.columns
            if any(key in column.lower() for key in ("location", "region", "area", "struct"))
        ]
    for i in range(len(units_df)):
        row = units_df.iloc[i]
        region = ""
        if "electrodes" in units_df.columns:
            region = _region_from_electrode_cell(row["electrodes"])
        if not region:
            for column in units_df.columns:
                lowered = column.lower()
                if any(key in lowered for key in ("location", "region", "brain_area")):
                    region = _text(row[column])
                    if region:
                        break
        if not region and electrodes is not None and location_cols:
            electrode_index = None
            for column in ("electrode_id", "electrode"):
                if column not in units_df.columns:
                    continue
                raw = row[column]
                if isinstance(raw, (int, np.integer)):
                    electrode_index = int(raw)
            if electrode_index is not None:
                if electrode_index in electrodes.index:
                    record = electrodes.loc[electrode_index]
                elif 0 <= electrode_index < len(electrodes):
                    record = electrodes.iloc[electrode_index]
                else:
                    record = None
                if record is not None:
                    for column in location_cols:
                        region = _text(record[column])
                        if region:
                            break
        regions.append(region or "unknown")
    return regions


def _behavior_series(nwb) -> dict:
    found = {}
    processing = getattr(nwb, "processing", None)
    if not processing:
        return found
    for module_name, module in processing.items():
        interfaces = getattr(module, "data_interfaces", {})
        for name, obj in interfaces.items():
            key = f"{module_name}/{name}"
            data = getattr(obj, "data", None)
            timestamps = getattr(obj, "timestamps", None)
            rate = getattr(obj, "rate", None)
            start = getattr(obj, "starting_time", None)
            if data is None:
                nested = {}
                children = getattr(obj, "spatial_series", None) or getattr(obj, "spatial", None)
                if isinstance(children, dict):
                    for child_name, child in children.items():
                        child_data = getattr(child, "data", None)
                        if child_data is None:
                            continue
                        nested[child_name] = _series_payload(child)
                    if nested:
                        found[key] = nested
                continue
            found[key] = _series_payload(obj)
    return found


def _series_payload(obj) -> dict:
    data = np.asarray(obj.data)
    timestamps = getattr(obj, "timestamps", None)
    if timestamps is not None:
        times = np.asarray(timestamps, dtype=float)
    else:
        rate = float(getattr(obj, "rate", 0.0) or 0.0)
        start = float(getattr(obj, "starting_time", 0.0) or 0.0)
        if rate > 0:
            times = start + np.arange(len(data), dtype=float) / rate
        else:
            times = np.arange(len(data), dtype=float)
    return {"data": data, "times": times, "unit": str(getattr(obj, "unit", ""))}


def load_session(path: str | Path) -> Session:
    path = Path(path)
    with NWBHDF5IO(str(path), "r", load_namespaces=True) as io:
        nwb = io.read()
        units = nwb.units.to_dataframe() if nwb.units is not None else pd.DataFrame()
        electrodes = _region_table(nwb)
        spikes = [_spike_times_for_row(units, i) for i in range(len(units))]
        spikes = _shift_broken_clock(spikes)
        regions = _unit_regions(units, electrodes) if len(units) else []
        # Neural Latents Benchmark note: the leading digit of the unit id is 1 for
        # PMd and 2 for M1, and the electrode index stored for M1 units is wrong.
        if "000140" in path.as_posix() and len(units):
            corrected = []
            for unit_id in units.index:
                digit = str(unit_id)[0]
                if digit == "1":
                    corrected.append("PMd")
                elif digit == "2":
                    corrected.append("M1")
                else:
                    corrected.append("unknown")
            regions = corrected
        if nwb.trials is not None:
            trials = nwb.trials.to_dataframe()
        else:
            trials = pd.DataFrame()
        intervals = {}
        if nwb.intervals:
            for name, table in nwb.intervals.items():
                try:
                    intervals[name] = table.to_dataframe()
                except Exception:
                    continue
        behavior = _behavior_series(nwb)
        session = Session(
            path=str(path),
            identifier=str(getattr(nwb, "identifier", path.stem)),
            subject=_subject_label(nwb),
            session_id=str(getattr(nwb, "session_id", "") or path.stem),
            spike_times=spikes,
            regions=regions,
            trials=trials,
            intervals=intervals,
            electrode_columns=list(electrodes.columns) if electrodes is not None else [],
            behavior=behavior,
        )
    return session


def _shift_broken_clock(spikes: list[np.ndarray]) -> list[np.ndarray]:
    """Put session 19 of DANDI:000207 onto the trial clock.

    That file stores spike times near -7e12 seconds. Trial times are ordinary
    session seconds. Subtracting the earliest finite spike keeps intervals and
    lines the trains up with the other sessions, whose spikes start near zero.
    """
    finite = [train[np.isfinite(train)] for train in spikes if len(train)]
    if not finite:
        return spikes
    earliest = min(float(train.min()) for train in finite)
    if abs(earliest) < 1e6:
        return spikes
    return [train - earliest if len(train) else train for train in spikes]


def hippocampal_mask(regions: list[str]) -> np.ndarray:
    keys = ("hippocamp", "ca1", "ca2", "ca3", "dentate")
    return np.array([any(key in region.lower() for key in keys) for region in regions], dtype=bool)


def describe_session(session: Session) -> dict:
    regions, counts = np.unique(session.regions, return_counts=True) if session.regions else ([], [])
    return {
        "path": session.path,
        "subject": session.subject,
        "session_id": session.session_id,
        "n_units": session.n_units,
        "n_hippocampal": int(hippocampal_mask(session.regions).sum()) if session.regions else 0,
        "regions": {str(region): int(count) for region, count in zip(regions, counts)},
        "trial_columns": list(session.trials.columns),
        "n_trials": int(len(session.trials)),
        "intervals": {name: list(frame.columns) for name, frame in session.intervals.items()},
        "behavior_keys": list(session.behavior),
        "electrode_columns": session.electrode_columns,
        "source": session.source,
    }
