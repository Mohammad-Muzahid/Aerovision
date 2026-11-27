# Edge–cloud architecture

> Status: built (after v1.0.1): `streaming/uplink.py` (edge), `backend/services/edge.py` and
> `backend/api/v1/edge.py` (site), mutual TLS with `scripts/mtls.sh`. Tested in `tests/integration/test_edge.py`
> and end to end with two API processes on this Mac (see below).

## As built

The edge node is the same application with `AEROVISION_EDGE_SITE_URL` set: cameras, detection, tracking,
zones, alerts and its own dashboard keep working with the site down. Every event for the topics `alert`,
`occupancy`, `camera_state` and `reid_handover` is written to a SQLite outbox (`data/edge-outbox.db`, bounded
by `AEROVISION_EDGE_OUTBOX_MAX`, default 100 000; when full the oldest go and are counted) and posted in
numbered batches to the site's `POST /api/v1/edge/ingest`. Rows are deleted only after the site answers with
the last sequence it stored, so an outage or a lost answer loses and duplicates nothing.

The site lists accepted nodes as `AEROVISION_EDGE_TOKENS=node=token,…`. It skips sequences it already has
(kept in `data/edge_nodes.json` across restarts), checks each event's shape, prefixes alert ids with the
node, and re-delivers events on its own bus with their original time: PostgreSQL history (Analytics),
incidents and Redis/Kafka then work as for local cameras. Video never leaves the edge.

**Mutual TLS.** `scripts/mtls.sh site [host…]` creates a private CA and the site certificate;
`scripts/mtls.sh node <id>` a client certificate per node. With `AEROVISION_EDGE_MTLS_PORT` set, the site
runs a second HTTPS listener in the same process that completes the handshake only for clients holding a
certificate from that CA, and refuses ingest on the main port (403). The node checks the site against the
same CA (`AEROVISION_EDGE_CA_FILE`) and presents `AEROVISION_EDGE_CLIENT_CERT`/`_KEY`. The token is still
required, so a node needs both.

**Checked end to end (two API processes on this Mac, site on 8011 with mTLS on 8799, edge on 5181):** a
camera added on the edge produced 2 events that reached the site over mTLS; with the site stopped, the next
event waited in the outbox (`connected: false, backlog: 1`) and was delivered after the site restarted
(`last_seq` 2 → 3, nothing repeated); a client without a certificate could not connect, a wrong token got
401, and ingest on the main port got 403. *System Health → Edge link* shows both sides.

**Not built:** cross-node Re-ID (each node links identities among its own cameras only) and floor positions
from edge cameras on the site's 3D view (calibrations stay on the node).

## Split

| Tier | Runs | Hardware |
|---|---|---|
| **Edge** (near cameras) | Decode, detection, tracking; emits compact events, not video | NVIDIA Jetson or a GPU server per terminal area; Apple Silicon Mac in development |
| **Site / cloud** | Re-ID across cameras, analytics, incidents, AI assistant, storage, dashboard | CPU services, optional GPU for VLM |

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
