# Re-identification (Re-ID)

> Status: implemented in Phase 3 (v0.4.0): `cv/reid/osnet.py`, `cv/reid/registry.py`, `cv/reid/service.py`,
> `GET /api/v1/reid`, dashboard page *Re-ID Intelligence*.

## As built

- **Model:** OSNet x1.0 trained on MSMT17 (weights by the OSNet author, MIT; MSMT17 is a research dataset).
  Input 128×256, output 512 numbers, L2-normalised. Ported network in `cv/reid/osnet.py`; the weights load with
  a strict key check.
- **Sampling:** per track at most one crop every 0.5 s, only when the person is ≥ 64 px tall, confidence ≥ 0.5
  and not cut off by the image edge. Crops are embedded in batches on one worker thread; when it falls behind,
  crops are dropped (counted), never frames.
- **Matching:** a track gets a global ID after 3 crops. Its mean vector is compared with each identity's
  prototype; the best at or above the threshold (default 0.6, `AEROVISION_REID_THRESHOLD`) is reused, otherwise
  a new ID starts. An ID held by another live track on the same camera is never reused. Once assigned, a track
  keeps its ID.
- **Two thresholds** (`cv/reid/registry.py`): similarity ≥ T_high (default 0.6, *Link threshold*) links at
  once; T_low ≤ s < T_high (default 0.45, *Candidate threshold*, `AEROVISION_REID_THRESHOLD_LOW`) makes the
  track a candidate that stays unlabelled until it has 8 crops, then is decided on their mean; below T_low a
  new ID starts. A best match less than 0.05 above the second best is ambiguous: it also waits, and then starts
  a new ID rather than merge two people. Both thresholds are in Settings → Re-ID.
- **Camera transition graph** (`cv/reid/transitions.py`): for every pair of calibrated cameras, the gap between
  their floor coverage areas (0 when they overlap) and the least walking time at 3 m/s. A match to an identity
  last seen on another camera less than that time ago (minus 1 s slack) is refused and counted. The gap is a
  straight line, so it is a lower bound; walls are not taken into account. Uncalibrated cameras are not
  constrained. Shown on *Re-ID Intelligence → Walking times*.
- **Handovers:** counted once, when a track on a new camera is linked, so overlapping views do not count a
  person walking back and forth.
- **Measured on this Mac (MPS):** the same crop and its mirror image score 0.97–0.99; four different people in
  the Ultralytics sample score 0.32–0.44. End to end, two cameras on the same stream linked both clearly visible
  people (similarity 0.97 and 0.997); people cut off by the frame edge were, by design, not identified.
  This is a sanity check, not an accuracy benchmark; no airport Re-ID data was evaluated.

## Original design

```text
person detection ─► crop ─► feature extractor ─► embedding (L2-normalised) ─► similarity ─► global ID
```

- **Embedding:** an open Re-ID model (e.g. OSNet family) trained on public datasets; 512-D vectors.
- **Matching:** cosine similarity between a track's mean embedding and active global identities, restricted to
  cameras that are physically reachable in the elapsed time (camera transition graph).
- **Thresholds (configurable):** `match ≥ T_high` → same identity; `T_low ≤ s < T_high` → candidate, needs more
  evidence; `< T_low` → new identity.
- **Identity:** a random global ID (`P-1024`) that expires with its track. No names, faces, images or
  embeddings are kept after expiry.

## Errors and their cost

| Error | Meaning | Effect | Mitigation |
|---|---|---|---|
| False positive | Two people merged into one ID | Wrong journey, wrong travel times | Higher `T_high`, transition-time constraints |
| False negative | One person split into two IDs | Under-counted transitions | Temporal smoothing, candidate state |

Similar clothing (uniforms, crew) raises false positives; lighting changes between cameras raise false
negatives. Both rates are measured on a labelled public set and reported per threshold, never assumed.
Re-ID output is for flow analytics only, never for identifying individuals.
