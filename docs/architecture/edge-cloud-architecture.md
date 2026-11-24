# Edge–cloud architecture

> Status: design.

## Split

| Tier | Runs | Hardware |
|---|---|---|
| **Edge** (near cameras) | Decode, detection, tracking; emits compact events, not video | NVIDIA Jetson or a GPU server per terminal area; Apple Silicon Mac in development |
| **Site / cloud** | Re-ID across cameras, analytics, incidents, AI copilot, storage, dashboard | CPU services, optional GPU for VLM |

Why: video is heavy and sensitive; events are small and anonymised. Processing at the edge keeps raw video local,
cuts bandwidth by orders of magnitude and keeps working through WAN outages (events are buffered and replayed).

## Development vs deployment

| Concern | Mac (development) | NVIDIA (deployment target) |
|---|---|---|
| Decode | OpenCV / FFmpeg (CPU, VideoToolbox) | NVDEC through GStreamer / DeepStream |
| Inference | PyTorch MPS, ONNX Runtime | TensorRT FP16/INT8 |
| Pipeline | Python stages (`video/pipelines`) | DeepStream pipeline (`video/gstreamer`) emitting the same events |
| Events | Kafka in Docker | Kafka cluster |

The contract between tiers is the event schema (`streaming/kafka`), so either edge implementation can feed the
same site services.

## Failure behaviour

- Edge loses the site link → events buffer locally (bounded), replay in order on reconnect.
- A camera fails → `CAMERA_OFFLINE` event, other cameras unaffected.
- Edge GPU overloaded → frames dropped at ingestion, `INFERENCE_LATENCY_HIGH` raised.
