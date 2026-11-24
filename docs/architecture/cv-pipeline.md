# Computer vision pipeline

> Status: Phase 1 implemented: capture → YOLO26n detection → ByteTrack → overlay → MJPEG, one pipeline per camera (`video/pipelines/camera.py`). Batching across cameras, Kafka events and zones follow in Phases 2, 5 and 6.

```text
Video source ─► Frame ingestion ─► Preprocessing ─► Detection ─► Tracking ─► Re-ID
                                                                    │
     Dashboard / AI agent ◄─ Kafka ◄─ Event generation ◄─ Analytics ◄─ Spatial mapping
```

| Stage | Package | Input → output | Notes |
|---|---|---|---|
| Video source | `video/sources` | camera/file → frames + timestamp | MP4, webcam, synthetic, RTSP |
| Ingestion | `video/pipelines` | frames → bounded queue | Drops oldest frames under load and counts them (`dropped_frames`) |
| Preprocessing | `cv/detection` | frame → letterboxed tensor | Resize to model input, normalise, batch across cameras |
| Detection | `cv/detection` + `inference/` | tensor → boxes, classes, scores | YOLO family; classes: person, baggage, trolley, wheelchair, vehicle |
| Tracking | `cv/tracking` | detections → tracks with local IDs | ByteTrack-style association (IoU + Kalman motion) |
| Re-ID | `cv/reid` | person crops → embeddings → global IDs | Anonymised; cosine similarity with thresholds |
| Spatial mapping | `cv/spatial` | image points → floor-plan coordinates | Ground-plane homography per camera |
| Analytics | `cv/analytics` | positions → density, queues, flow | Per zone, sliding windows |
| Events | `streaming/producers` | facts → versioned events | Only changes and thresholds, not every box |

## Design rules

- Each stage is a class with one method taking a typed input and returning a typed output; stages are
  composed by `video/pipelines`, so any stage can be tested alone and swapped.
- Timing is measured per stage (latency histogram per stage and camera) from the first implementation.
- The detector runs batched across cameras on one device; tracking runs per camera on the CPU.
- Back-pressure: if inference is slower than the cameras, frames are dropped at ingestion (never queued
  without bound), and the drop rate is a first-class metric and alert.
