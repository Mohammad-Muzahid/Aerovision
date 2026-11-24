# video — ingestion

Turns cameras into frames with timestamps and camera metadata.

| Folder | Contents | Phase |
|---|---|---|
| `sources/` | `VideoSource` interface; MP4 file, webcam and synthetic sources | 1–2 |
| `rtsp/` | RTSP client with reconnect and back-off | 2 |
| `gstreamer/` | GStreamer and DeepStream pipelines (NVIDIA deployment) | 5 |
| `pipelines/` | Frame scheduling: decode → batch → inference → results | 1–2 |
| `metadata/` | Frame and camera metadata, clock synchronisation between cameras | 2 |
