# cv — computer vision algorithms

Pure algorithms: they take frames, detections or coordinates and return results. They know nothing about HTTP,
Kafka or which GPU runs the model (that is `inference/`).

| Folder | Contents | Phase |
|---|---|---|
| `detection/` | Detector wrappers (YOLO), pre- and post-processing, class mapping | 1 |
| `tracking/` | Multi-object tracking (ByteTrack-style), track lifecycle | 1 |
| `reid/` | Person crops → embeddings → similarity → anonymised global IDs | 3 |
| `calibration/` | Intrinsics, distortion, extrinsics, homography estimation | 4 |
| `spatial/` | Image ↔ world ↔ map coordinate transforms, zones | 4 |
| `multiview/` | Multi-view geometry: triangulation, 3D position estimation (`3d` is not a valid Python package name) | 4 |
| `analytics/` | Density, queues, dwell time, flow between zones | 2 |
| `common/` | Shared types (boxes, tracks, frames) and geometry helpers | 1 |
