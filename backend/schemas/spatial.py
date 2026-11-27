from pydantic import BaseModel, Field

Point = tuple[float, float]


class CalibrationIn(BaseModel):
    image_points: list[Point] = Field(min_length=4, max_length=20)  # normalised 0-1
    floor_points: list[Point] = Field(min_length=4, max_length=20)  # metres


class CalibrationOut(BaseModel):
    camera_id: str
    image_points: list[Point]
    floor_points: list[Point]
    error_m: float
    coverage: list[Point]


class FloorPersonOut(BaseModel):
    id: str
    x: float
    y: float
    cameras: list[str]
    trail: list[Point]
    height_m: float | None = None  # triangulated from 2+ cameras
    method: str = "single"  # single, fused or triangulated


class FloorCameraOut(BaseModel):
    camera_id: str
    error_m: float
    coverage: list[Point]
    position: tuple[float, float, float] | None = None  # camera position estimated from its calibration
    hfov_deg: float | None = None
    focal_estimated: bool = False


class DensityCellOut(BaseModel):
    col: int
    row: int
    person_seconds: float


class SpatialOut(BaseModel):
    width: float
    height: float
    cell: float
    window_seconds: float
    people: list[FloorPersonOut]
    cameras: list[FloorCameraOut]
    density: list[DensityCellOut]
