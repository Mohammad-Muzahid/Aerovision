# Detection

> Status: implemented in Phase 1 (`cv/detection/yolo.py`). Vehicles (car, bus, truck) come from COCO. Trolleys
> and wheelchairs come from an optional open-vocabulary model (YOLOE), zero-shot and not fine-tuned.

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
- **Vehicles:** COCO car (2), bus (5) and truck (7) are detected by the default model (kerbside and apron
  cameras). They do not count towards zone occupancy, which counts people.
- **Trolleys and wheelchairs (optional):** `make models-extended` builds `models/detection/yoloe-26s-airport.pt`:
  Ultralytics YOLOE prompted with "luggage cart" and "wheelchair" next to the classes above, saved with the
  prompts fixed so it needs no text encoder at run time. Choose it in Settings → Detection model. Class names
  are mapped by name, so its ids match the default model (trolley 80 and wheelchair 81 are this project's ids).
  **Small check, not a benchmark** (6 Wikimedia Commons photos, 4 with trolleys or carts, 2 with wheelchairs,
  confidence ≥ 0.2): yoloe-26s found trolleys in 2 of 4 and a wheelchair in 1 of 2 (score 0.32); yoloe-26m
  found both wheelchairs (0.36–0.41) and no trolleys; both called an apron baggage cart a truck. Treat these
  classes as unreliable until fine-tuned on labelled airport images; no such data is in this project.
- **Evaluation:** mAP@0.5 and mAP@0.5:0.95 on a held-out set; results stored in `benchmarks/results`, never
  quoted from a model card as if measured here.
