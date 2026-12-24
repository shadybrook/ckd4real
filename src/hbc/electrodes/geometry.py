"""Place the hypothetical array and find which neurons each contact can see."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import yaml

CONFIG_PATH = Path(__file__).resolve().parents[3] / "configs" / "electrodes.yaml"


def load_config(path: Path | None = None) -> dict:
    path = path or CONFIG_PATH
    with path.open() as handle:
        return yaml.safe_load(handle)


def validate_config(config: dict) -> None:
    research = config["neuralink_research_2019"]
    if research["threads_max"] * research["electrodes_per_thread"] != research["electrodes_max"]:
        raise ValueError("2019 thread and electrode totals do not multiply")
    n1 = config["neuralink_n1"]
    if n1["threads"] * n1["electrodes_per_thread"] != n1["electrodes"]:
        raise ValueError("N1 inferred electrodes per thread do not multiply to 1024")
    if n1["electrodes_per_thread_status"] != "inferred":
        raise ValueError("N1 electrodes per thread must stay marked inferred")
    hochberg = config["utah_braingate_hochberg2006"]
    if hochberg["recording_channels"] != 96 or hochberg["electrodes_on_array"] != 100:
        raise ValueError("Hochberg 2006 channel counts changed")
    if hochberg["length_mm"] != 1:
        raise ValueError("Hochberg 2006 electrode length is 1 mm")
    maynard = config["utah_uiea_maynard1997"]
    if maynard["needle_length_mm"] != 1.2 or maynard["spacing_um"] is not None:
        raise ValueError("Maynard 1997 length or spacing does not match the sourced fields")
    for name in (
        "neuralink_research_2019",
        "neuralink_n1",
        "utah_braingate_hochberg2006",
        "utah_uiea_maynard1997",
    ):
        if config[name]["can_stimulate"] is not False:
            raise ValueError(f"{name} is a recording description and cannot be marked stim-capable")
    hypo = config["hypothetical_hippocampal_array"]
    if not hypo["model_only"] or not hypo["stim_capable_in_model"]:
        raise ValueError("hippocampal array must stay flagged as a model")
    if hypo["insertion_depth_mm"] is not None:
        raise ValueError("no sourced insertion depth should be filled in")


def place_array(config: dict | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Return electrode positions in metres and a boolean stim-capable mask.

    Threads lie on a cylindrical arc. Positions are a model geometry.
    """
    config = config or load_config()
    hypo = config["hypothetical_hippocampal_array"]
    n_threads = int(hypo["threads"])
    per_thread = int(hypo["electrodes_per_thread"])
    along = float(hypo["spacing_along_thread_um"]) * 1e-6
    across = float(hypo["thread_spacing_um"]) * 1e-6
    radius = float(hypo["curvature_radius_mm"]) * 1e-3
    every = int(hypo["stim_capable_every_nth"])
    positions = []
    stim = []
    for thread in range(n_threads):
        theta = (thread - (n_threads - 1) / 2) * (across / radius)
        for site in range(per_thread):
            y_pos = (site - (per_thread - 1) / 2) * along
            x_pos = radius * np.sin(theta)
            z_pos = radius * (1.0 - np.cos(theta))
            positions.append((x_pos, y_pos, z_pos))
            stim.append((site % every) == 0)
    return np.asarray(positions, dtype=float), np.asarray(stim, dtype=bool)


def place_neurons(n_neurons: int, electrode_xyz: np.ndarray, sigma_m: float, rng: np.random.Generator) -> np.ndarray:
    """Anchor each neuron near a random electrode, then add Gaussian scatter."""
    if n_neurons < 1:
        return np.zeros((0, 3))
    anchors = rng.integers(0, len(electrode_xyz), size=n_neurons)
    noise = rng.normal(0.0, sigma_m, size=(n_neurons, 3))
    return electrode_xyz[anchors] + noise


def neurons_near_electrodes(neuron_xyz: np.ndarray, electrode_xyz: np.ndarray, radius_m: float) -> list[np.ndarray]:
    """For each neuron, electrode indices within radius. Chunked so 100k stays in memory."""
    neighbors = []
    if len(neuron_xyz) == 0:
        return neighbors
    radius_sq = radius_m * radius_m
    chunk = 512
    for start in range(0, len(neuron_xyz), chunk):
        block = neuron_xyz[start : start + chunk]
        delta = block[:, None, :] - electrode_xyz[None, :, :]
        dist_sq = np.einsum("ijk,ijk->ij", delta, delta)
        for row in dist_sq:
            neighbors.append(np.flatnonzero(row <= radius_sq))
    return neighbors


def coverage_summary(neighbors: list[np.ndarray], n_electrodes: int) -> dict:
    seen = np.zeros(n_electrodes, dtype=int)
    n_with_contact = 0
    for electrodes in neighbors:
        if len(electrodes):
            n_with_contact += 1
            seen[electrodes] += 1
    return {
        "n_neurons": len(neighbors),
        "n_electrodes": n_electrodes,
        "neurons_seen_by_at_least_one": n_with_contact,
        "electrodes_with_a_neuron": int(np.count_nonzero(seen)),
        "mean_neurons_per_electrode": float(seen.mean()) if n_electrodes else 0.0,
        "source": "simulation",
    }
