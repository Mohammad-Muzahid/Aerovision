# Detection

> Status: implemented in Phase 1 (`cv/detection/yolo.py`). Trolley, wheelchair and vehicle classes are still planned.

- **Model:** a YOLO-family detector, starting from public COCO weights (person, suitcase, handbag, backpack,
  car, …) mapped to the project's classes: person, baggage, trolley, wheelchair, vehicle. Trolley and
  wheelchair are not COCO classes: they need fine-tuning on public or synthetic data (documented when done).
- **Input:** letterboxed to the model size (e.g. 640×640), batched across cameras.
- **Output:** boxes in source-image pixels, class, score; non-maximum suppression inside the backend.
- **Thresholds:** per class, in configuration (people need a lower threshold than baggage in crowded scenes).
- **Licence:** Ultralytics YOLO (YOLO26n) is AGPL-3.0, so the project is AGPL-3.0. Recorded in `models/README.md`.
- **Phase 1 implementation:** YOLO26n with ByteTrack via Ultralytics `track()`, one tracker per camera, COCO
  classes person, backpack, handbag and suitcase, confidence 0.35, input 640 (all in settings). Inference from
  all cameras is serialised through one lock because PyTorch MPS is not safe across threads.
- **Evaluation:** mAP@0.5 and mAP@0.5:0.95 on a held-out set; results stored in `benchmarks/results`, never
  quoted from a model card as if measured here.
