"""Shared wording so every report states what a result is, and what it is not."""

SIMULATION_LIMIT = (
    "A simulation can show that a write strategy works inside this model. "
    "It does not show that the strategy works in a real brain. The simulation "
    "is for debugging the software, comparing write strategies with each other, "
    "and checking whether the model is close enough to real recordings for that "
    "comparison to mean something. Real validation needs closed-loop animal work "
    "or clinical stimulation studies with ethics approval."
)


def source_banner(kind: str) -> str:
    """kind is 'real_recording' or 'simulation'."""
    if kind == "real_recording":
        origin = "This result is from real recordings."
    elif kind == "simulation":
        origin = "This result is from the simulation, not from a brain."
    else:
        origin = f"This result is from: {kind}."
    return origin + " " + SIMULATION_LIMIT
