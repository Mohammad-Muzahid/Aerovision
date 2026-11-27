"""Detection results shared by every detector and tracker."""

from __future__ import annotations

from dataclasses import dataclass, field

# Classes relevant to a terminal. Keys below 80 are COCO class ids as used by the pretrained YOLO weights.
# COCO has no trolley or wheelchair: ids 80 and 81 are this project's own, and only an open-vocabulary model
# (YOLOE built by scripts/models/build_yoloe_airport.py) finds them. A model's own class names are mapped to
# these by name, so both kinds of model give the same ids.
AIRPORT_CLASSES: dict[int, str] = {
    0: "person",
    24: "backpack",
    26: "handbag",
    28: "suitcase",
    2: "car",
    5: "bus",
    7: "truck",
    80: "trolley",
    81: "wheelchair",
}
LUGGAGE_CLASSES: frozenset[int] = frozenset({24, 26, 28})
VEHICLE_CLASSES: frozenset[int] = frozenset({2, 5, 7})
# names an open-vocabulary model is prompted with, and what they mean here
CLASS_ALIASES: dict[str, str] = {
    "luggage cart": "trolley",
    "luggage trolley": "trolley",
    "baggage cart": "trolley",
}


@dataclass(frozen=True)
class Detection:
    class_id: int
    label: str
    confidence: float
    box: tuple[float, float, float, float]  # x1, y1, x2, y2 in pixels
    track_id: int | None = None  # set once the tracker has confirmed the object

    @property
    def centre(self) -> tuple[float, float]:
        x1, y1, x2, y2 = self.box
        return (x1 + x2) / 2, (y1 + y2) / 2

    @property
    def foot_point(self) -> tuple[float, float]:
        """Bottom-centre of the box: where a person touches the floor (used for ground-plane mapping)."""
        x1, _, x2, y2 = self.box
        return (x1 + x2) / 2, y2


@dataclass(frozen=True)
class StageTimes:
    """Measured milliseconds for one frame. Values come from timers, never from estimates."""

    preprocess: float = 0.0
    inference: float = 0.0
    postprocess: float = 0.0  # includes non-maximum suppression and tracker update
    extras: dict[str, float] = field(default_factory=dict)
