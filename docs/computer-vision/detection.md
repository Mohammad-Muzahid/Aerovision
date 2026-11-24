# Detection

> Status: design; implemented in Phase 1.

- **Model:** a YOLO-family detector, starting from public COCO weights (person, suitcase, handbag, backpack,
  car, …) mapped to the project's classes: person, baggage, trolley, wheelchair, vehicle. Trolley and
  wheelchair are not COCO classes: they need fine-tuning on public or synthetic data (documented when done).
- **Input:** letterboxed to the model size (e.g. 640×640), batched across cameras.
- **Output:** boxes in source-image pixels, class, score; non-maximum suppression inside the backend.
- **Thresholds:** per class, in configuration (people need a lower threshold than baggage in crowded scenes).
- **Licence:** each model's licence is recorded in `models/README.md` before use; some YOLO releases are AGPL,
  which matters for distribution.
- **Evaluation:** mAP@0.5 and mAP@0.5:0.95 on a held-out set; results stored in `benchmarks/results`, never
  quoted from a model card as if measured here.
