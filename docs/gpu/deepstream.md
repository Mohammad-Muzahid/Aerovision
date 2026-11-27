# NVIDIA DeepStream

> Architecture only until NVIDIA hardware is available. Not runnable on macOS.

DeepStream builds the whole video path on the GPU with GStreamer:

```text
RTSP sources ─► nvv4l2decoder (NVDEC) ─► nvstreammux (batch) ─► nvinfer (TensorRT detector)
   ─► nvtracker ─► nvinfer (secondary: Re-ID features) ─► nvmsgconv ─► nvmsgbroker (Kafka)
```

## How it fits

- It replaces the Python ingestion → detection → tracking stages at the edge with one GPU pipeline.
- It must publish the **same event schemas** as the Python pipeline (`streaming/kafka`), so analytics, incidents,
  the assistant and the dashboard do not change.
- Pipeline definitions and custom parsers live in `video/gstreamer/`.

## What can be prepared on the Mac

The pipeline configuration, the event mapping from DeepStream metadata to project events (with unit tests on
recorded metadata), and the container definition. Running and benchmarking it requires an NVIDIA GPU or Jetson.
