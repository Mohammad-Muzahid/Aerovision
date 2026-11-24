# Re-identification (Re-ID)

> Status: design; implemented in Phase 3.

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
