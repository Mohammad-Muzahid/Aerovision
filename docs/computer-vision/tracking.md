# Multi-object tracking

> Status: design; implemented in Phase 1.

**Approach:** tracking-by-detection, ByteTrack-style.

1. Predict each track's box with a constant-velocity Kalman filter.
2. Match high-confidence detections to tracks by IoU (Hungarian assignment).
3. Match the remaining low-confidence detections to unmatched tracks (recovers occluded people).
4. Unmatched detections start tentative tracks; tracks confirm after *n* hits and end after *m* missed frames.

**Why ByteTrack-style:** strong accuracy for its cost, no appearance model needed per camera, CPU-friendly.
Appearance is handled once, across cameras, by Re-ID.

**Metrics:** MOTA, IDF1 and HOTA on a public benchmark sequence, plus ID switches per minute on the demo clips.
**Known failure modes:** long occlusions in dense queues (ID switches), people entering in groups, reflections
on glass.
