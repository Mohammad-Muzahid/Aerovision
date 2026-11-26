"""Your floor plan: rooms side by side, walls drawn with the pencil, doors, and where each camera is mounted.

Positions are metres from the top-left corner of the whole floor (x to the right, y down the map), the same
coordinates as calibration and live positions. Saved to ``data/floor_layout.json`` next to the cameras.
"""

from __future__ import annotations

from pydantic import BaseModel, Field, model_validator

MAX_SIDE = 200.0  # metres; the whole floor fits in this square
DOOR_MIN, DOOR_MAX = 0.3, 20.0  # metres wide
OVERLAP_M2 = 0.01  # rooms may touch (share a wall) but not overlap


class Room(BaseModel):
    id: str = Field(min_length=1, max_length=40, pattern=r"^[\w-]+$")
    name: str = Field(min_length=1, max_length=60)
    x: float = Field(ge=0, le=MAX_SIDE)
    y: float = Field(ge=0, le=MAX_SIDE)
    width: float = Field(ge=1, le=60)  # left to right on the map
    depth: float = Field(ge=1, le=60)  # top to bottom on the map


class Wall(BaseModel):
    x1: float = Field(ge=0, le=MAX_SIDE)
    y1: float = Field(ge=0, le=MAX_SIDE)
    x2: float = Field(ge=0, le=MAX_SIDE)
    y2: float = Field(ge=0, le=MAX_SIDE)


class Door(BaseModel):
    """A doorway: an opening on a wall from (x1, y1) to (x2, y2)."""

    x1: float = Field(ge=0, le=MAX_SIDE)
    y1: float = Field(ge=0, le=MAX_SIDE)
    x2: float = Field(ge=0, le=MAX_SIDE)
    y2: float = Field(ge=0, le=MAX_SIDE)

    @model_validator(mode="after")
    def _width(self) -> Door:
        if not DOOR_MIN <= ((self.x2 - self.x1) ** 2 + (self.y2 - self.y1) ** 2) ** 0.5 <= DOOR_MAX:
            raise ValueError("A door must be 0.3 to 20 m wide")
        return self


class CameraPin(BaseModel):
    """Where a camera is mounted and which way it looks (degrees, 0 = right on the map, 90 = down)."""

    camera_id: str = Field(min_length=1, max_length=64)
    x: float = Field(ge=0, le=MAX_SIDE)
    y: float = Field(ge=0, le=MAX_SIDE)
    heading: float = Field(ge=-360, le=360)


class FloorLayout(BaseModel):
    rooms: list[Room] = Field(min_length=1, max_length=20)
    walls: list[Wall] = Field(default_factory=list, max_length=300)
    doors: list[Door] = Field(default_factory=list, max_length=200)
    cameras: list[CameraPin] = Field(default_factory=list, max_length=50)

    @model_validator(mode="after")
    def _check(self) -> FloorLayout:
        if len({r.id for r in self.rooms}) != len(self.rooms):
            raise ValueError("Two rooms have the same id")
        if len({c.camera_id for c in self.cameras}) != len(self.cameras):
            raise ValueError("A camera is placed twice")
        for r in self.rooms:
            if r.x + r.width > MAX_SIDE or r.y + r.depth > MAX_SIDE:
                raise ValueError(f"{r.name} goes past {MAX_SIDE:.0f} m")
        for i, a in enumerate(self.rooms):
            for b in self.rooms[i + 1 :]:
                w = min(a.x + a.width, b.x + b.width) - max(a.x, b.x)
                h = min(a.y + a.depth, b.y + b.depth) - max(a.y, b.y)
                if w > 0 and h > 0 and w * h > OVERLAP_M2:
                    raise ValueError(f"{a.name} and {b.name} overlap")
        return self

    def size(self) -> tuple[float, float]:
        """The whole floor: from the top-left corner to the furthest room edge, wall or camera."""
        xs = [r.x + r.width for r in self.rooms] + [max(w.x1, w.x2) for w in self.walls]
        ys = [r.y + r.depth for r in self.rooms] + [max(w.y1, w.y2) for w in self.walls]
        xs += [c.x for c in self.cameras]
        ys += [c.y for c in self.cameras]
        return round(max(xs), 3), round(max(ys), 3)


class LayoutIn(FloorLayout):
    # metres the whole floor moved right and down (a room added on the left or behind): calibrations move too
    shift: tuple[float, float] = (0.0, 0.0)

    @model_validator(mode="after")
    def _shift(self) -> LayoutIn:
        if any(abs(v) > MAX_SIDE for v in self.shift):
            raise ValueError("shift is out of range")
        return self


def default_layout(width: float = 6.0, depth: float = 5.0) -> FloorLayout:
    return FloorLayout(rooms=[Room(id="room-1", name="Room 1", x=0, y=0, width=width, depth=depth)])
