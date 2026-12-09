"""Build labeled trials from the columns that are actually in each file."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from hbc.data.nwb_load import Session, hippocampal_mask


@dataclass
class Task:
    name: str
    description: str
    onsets: np.ndarray
    labels: np.ndarray
    unit_indices: np.ndarray
    population: str
    subject: str
    session_id: str
    path: str
    source: str = "real_recording"

    @property
    def n_classes(self) -> int:
        return len(set(self.labels.tolist()))


def _clean_labels(series: pd.Series) -> pd.Series:
    text = series.astype(str).str.strip()
    bad = text.str.lower().isin({"", "nan", "none", "na", "<na>"})
    text = text.mask(bad)
    return text


def _task_from_frame(
    frame: pd.DataFrame,
    onset_column: str,
    label_column: str,
    name: str,
    description: str,
    session: Session,
    population: str,
    unit_indices: np.ndarray,
    label_map: dict | None = None,
    row_mask: pd.Series | None = None,
) -> Task | None:
    if onset_column not in frame.columns or label_column not in frame.columns:
        return None
    data = frame
    if row_mask is not None:
        data = frame.loc[row_mask]
    onsets = pd.to_numeric(data[onset_column], errors="coerce")
    labels = _clean_labels(data[label_column])
    if label_map:
        labels = labels.map(lambda value: label_map.get(value, value) if pd.notna(value) else value)
    keep = onsets.notna() & labels.notna()
    onsets = onsets[keep].to_numpy(dtype=float)
    labels = labels[keep].to_numpy(dtype=str)
    if len(onsets) < 8 or len(set(labels.tolist())) < 2:
        return None
    return Task(
        name=name,
        description=description,
        onsets=onsets,
        labels=labels,
        unit_indices=np.asarray(unit_indices, dtype=int),
        population=population,
        subject=session.subject,
        session_id=session.session_id,
        path=session.path,
        source=session.source,
    )


def _populations(session: Session) -> list[tuple[str, np.ndarray]]:
    all_units = np.arange(session.n_units)
    hipp = np.flatnonzero(hippocampal_mask(session.regions))
    groups = [("all_units", all_units)]
    if len(hipp) and len(hipp) < len(all_units):
        groups.append(("hippocampus", hipp))
    elif len(hipp) == len(all_units) and len(hipp):
        groups = [("hippocampus", hipp)]
    return groups


def declarative_tasks(session: Session) -> list[Task]:
    """DANDI:000004 recognition phase. Labels follow the NWB column descriptions."""
    trials = session.trials
    if trials.empty or "stim_phase" not in trials.columns:
        return []
    phase = trials["stim_phase"].astype(str).str.lower()
    recog = phase.str.contains("recog")
    tasks = []
    old_new_map = {
        "0": "old",
        "1": "new",
        "0.0": "old",
        "1.0": "new",
    }
    for population, indices in _populations(session):
        if len(indices) < 1:
            continue
        category = _task_from_frame(
            trials,
            "stim_on_time",
            "category_name",
            "image_category",
            "Recognition-phase image category. Ground-truth stimulus label from category_name.",
            session,
            population,
            indices,
            row_mask=recog,
        )
        if category:
            tasks.append(category)
        old_new = _task_from_frame(
            trials,
            "stim_on_time",
            "new_old_labels_recog",
            "old_new",
            "Recognition ground truth. Column description: 0 = old (shown at learning), 1 = new.",
            session,
            population,
            indices,
            label_map=old_new_map,
            row_mask=recog,
        )
        if old_new:
            tasks.append(old_new)
    return tasks


def _clip_boundary(name: str) -> str:
    text = str(name)
    prefix = text.split("_", 1)[0].upper()
    return {
        "NB": "no_boundary",
        "SB": "soft_boundary",
        "HB": "hard_boundary",
    }.get(prefix, "")


def boundary_tasks(session: Session) -> list[Task]:
    """DANDI:000207. Labels are the ones documented in the NWB columns or clip names."""
    tasks = []
    recognition = session.intervals.get("recognition_table")
    encoding = session.intervals.get("encoding_table")
    boundary_map = {"1": "no_boundary", "2": "soft_boundary", "3": "hard_boundary", "1.0": "no_boundary", "2.0": "soft_boundary", "3.0": "hard_boundary"}
    stimuli_map = {"1": "target", "0": "foil", "1.0": "target", "0.0": "foil"}
    for population, indices in _populations(session):
        if recognition is not None:
            target = _task_from_frame(
                recognition,
                "start_time",
                "stimuli_type",
                "recognition_target_foil",
                "Recognition image onset. stimuli_type description: 1 = target, 0 = foil.",
                session,
                population,
                indices,
                label_map=stimuli_map,
            )
            if target:
                tasks.append(target)
            boundary = _task_from_frame(
                recognition,
                "start_time",
                "boundary_type",
                "recognition_boundary",
                "Recognition image onset. boundary_type description: 1 = no boundary, 2 = soft, 3 = hard.",
                session,
                population,
                indices,
                label_map=boundary_map,
            )
            if boundary:
                tasks.append(boundary)
        if encoding is not None and "Clip_name" in encoding.columns and "start_time" in encoding.columns:
            labels = encoding["Clip_name"].map(_clip_boundary)
            frame = encoding.copy()
            frame["clip_boundary"] = labels
            encoded = _task_from_frame(
                frame,
                "start_time",
                "clip_boundary",
                "encoding_clip_boundary",
                "Video onset. Boundary class taken from the clip-name prefix (NB, SB, HB), because stimCategory values in the files are 0, 1, and 2 while the column description numbers them 1, 2, and 3.",
                session,
                population,
                indices,
            )
            if encoded:
                tasks.append(encoded)
            if "boundary1_time" in encoding.columns:
                times = pd.to_numeric(encoding["boundary1_time"], errors="coerce")
                valid = times.notna() & (times > 0) & frame["clip_boundary"].ne("")
                aligned = frame.loc[valid].copy()
                aligned["boundary1_time"] = times.loc[valid]
                at_boundary = _task_from_frame(
                    aligned,
                    "boundary1_time",
                    "clip_boundary",
                    "encoding_at_boundary",
                    "Aligned to boundary1_time. Same clip-prefix labels. NB clips use this timestamp as a within-clip reference, per the column description.",
                    session,
                    population,
                    indices,
                )
                if at_boundary:
                    tasks.append(at_boundary)
    return tasks


def maze_condition_task(session: Session) -> Task | None:
    trials = session.trials
    if trials.empty or "maze_id" not in trials.columns or "go_cue_time" not in trials.columns:
        return None
    return _task_from_frame(
        trials,
        "go_cue_time",
        "maze_id",
        "maze_condition",
        "Maze condition id at the go cue. Motor-cortex sanity check, not a memory label.",
        session,
        "all_units",
        np.arange(session.n_units),
    )
