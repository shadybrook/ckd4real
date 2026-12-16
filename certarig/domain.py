"""Data-only board profiles and deterministic window checks."""

import itertools
from bisect import bisect_left, bisect_right
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Key = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,96}$")]
Text = Annotated[str, Field(min_length=1, max_length=200)]
Number = Annotated[float, Field(ge=-1e12, le=1e12)]
Size = Annotated[float, Field(gt=0, le=10000)]


class Record(BaseModel):
    model_config = ConfigDict(
        extra="forbid", strict=True, allow_inf_nan=False, str_strip_whitespace=True
    )


class Part(Record):
    ref: Text
    value: str = Field(max_length=300)
    x: Number
    y: Number
    w: Size
    h: Size
    side: Literal["front", "back"]
    role: Literal["series", "shunt", "measured"] | None = None
    note: str = Field(default="", max_length=400)


class Channel(Record):
    id: Key
    label: Text
    unit: Annotated[str, Field(min_length=1, max_length=20)]
    refs: list[Text]


class Check(Record):
    label: Text
    channel: Key
    low: Number
    high: Number
    start: Number
    end: Number

    def window(self, times, channels):
        if self.channel not in channels or self.low >= self.high:
            raise ValueError("Select an existing channel and increasing limits.")
        if not times[0] <= self.start <= self.end <= times[-1]:
            raise ValueError("Choose a window inside the recording.")
        left, right = bisect_left(times, self.start), bisect_right(times, self.end)
        if left >= right:
            raise ValueError("No sample in this window.")
        return slice(left, right)


class SavedCheck(Check):
    expected: Literal["normal", "fault", "loss"] | None = None


class Event(Record):
    time: Number
    label: Text


class Case(Record):
    id: Key
    label: Text
    expected: Literal["normal", "fault", "loss"]
    samples: list[list[Number]] = Field(min_length=2, max_length=100000)
    checks: list[SavedCheck] = Field(min_length=1, max_length=64)
    condition: str = Field(default="", max_length=500)
    question: str = Field(default="", max_length=500)
    boundary: str = Field(default="", max_length=500)
    events: list[Event] = Field(default_factory=list, max_length=8)


class Board(Record):
    id: Key
    name: Text
    revision: Text
    limits: str = Field(min_length=1, max_length=4000)
    hashes: dict[Text, Annotated[str, Field(pattern="^[a-fA-F0-9]{64}$")]]
    width: Size
    height: Size
    parts: list[Part] = Field(min_length=1, max_length=5000)
    channels: list[Channel] = Field(min_length=1, max_length=64)
    cases: list[Case] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def validate_links(self):
        refs = {p.ref for p in self.parts}
        channels = {c.id for c in self.channels}
        if (
            len(refs) != len(self.parts)
            or len(channels) != len(self.channels)
            or len({c.id for c in self.cases}) != len(self.cases)
        ):
            raise ValueError("Duplicate part reference, channel or case ID.")
        for p in self.parts:
            if not (
                -p.w / 2 <= p.x <= self.width + p.w / 2
                and -p.h / 2 <= p.y <= self.height + p.h / 2
            ):
                raise ValueError(f"{p.ref} lies outside the board.")
        for channel in self.channels:
            if not set(channel.refs) <= refs:
                raise ValueError(f"Unknown part on {channel.id}.")
        for case in self.cases:
            if any(len(row) != len(channels) + 1 for row in case.samples):
                raise ValueError(
                    "Each sample needs time in ms and one value per channel."
                )
            times = [r[0] for r in case.samples]
            if any(b <= a for a, b in itertools.pairwise(times)):
                raise ValueError("Sample timestamps must increase.")
            for check in case.checks:
                check.window(times, channels)
            if any(not times[0] <= event.time <= times[-1] for event in case.events):
                raise ValueError("Place each event inside the recording.")
        for part in self.parts:
            if part.role is not None and not part.note:
                raise ValueError(f"Add an explanation for {part.ref}.")
        return self


class Request(Record):
    board: Key
    source: Literal["simulated", "replay", "spice"]
    case_id: Key | None = None
    index: int | None = Field(default=None, ge=0)
    check: Check | None = None

    def select(self, board):
        cases = [c for c in board.cases if self.case_id is None or c.id == self.case_id]
        if not cases or (
            self.case_id is None and (self.check or self.index is not None)
        ):
            raise ValueError("Select a recording for this check.")
        if self.check:
            if self.index is not None:
                raise ValueError("Choose either a custom check or a saved check.")
            if self.source != "spice":
                self.check.window(
                    [r[0] for r in cases[0].samples], {c.id for c in board.channels}
                )
            return [(cases[0], [self.check], "normal")]
        if self.index is not None:
            if self.index >= len(cases[0].checks):
                raise ValueError("Unknown check.")
            return [(cases[0], [cases[0].checks[self.index]], cases[0].expected)]
        return [(case, case.checks, case.expected) for case in cases]


def evaluate(board, case, check, expected, rows):
    if isinstance(check, SavedCheck) and check.expected:
        expected = check.expected
    channels = {c.id: i for i, c in enumerate(board.channels)}
    window = check.window([row[0] for row in rows], channels)
    column = channels[check.channel] + 1
    unit = board.channels[column - 1].unit
    points = rows[window]
    smallest = min(points, key=lambda row: row[column])
    largest = max(points, key=lambda row: row[column])
    minimum, maximum = smallest[column], largest[column]
    worst = smallest if check.low - minimum >= maximum - check.high else largest
    inside = minimum >= check.low and maximum <= check.high
    if expected == "loss":
        passed = minimum < check.low
        message = (
            "Expected voltage drop detected."
            if passed
            else "Expected drop not detected."
        )
    elif expected == "fault":
        passed = not inside
        message = "Control fault detected." if passed else "Control fault missed."
    else:
        passed = inside
        message = "All samples within limits." if passed else "Unexpected excursion."
    if not inside:
        message += f" {worst[column]:.5g} {unit} at {worst[0]:.5g} ms is outside {check.low:g}–{check.high:g} {unit}."
    return dict(
        **check.model_dump(exclude={"expected"}),
        case_id=case.id,
        unit=unit,
        min=minimum,
        max=maximum,
        time=worst[0],
        expected=expected,
        inside=inside,
        passed=passed,
        message=message,
    )
