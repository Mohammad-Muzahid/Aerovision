# models — trained weights

Weights never go into git; `scripts/models/` downloads or converts them. Code that loads models is in `cv/` and
`inference/`.

| Folder | Contents |
|---|---|
| `detection/` | Detector weights (e.g. YOLO `.pt`, exported `.onnx`, TensorRT `.engine` built on the target GPU) |
| `tracking/` | Tracker parameters, if learned |
| `reid/` | Re-ID feature extractor weights |

Record every model here: name, version, source URL, licence, training data, input size, and the commit that
introduced it. TensorRT engines are hardware-specific: build them on the GPU that runs them.

## Models in use

| Model | Version | Source | Licence | Trained on | Input | Since |
|---|---|---|---|---|---|---|
| OSNet x1.0 MSMT17 (Re-ID) | huggingface.co/kaiyangzhou/osnet | `make models` downloads it | MIT (weights); MSMT17 dataset is research-only | MSMT17 (person Re-ID) | 128×256 | 0.4.0 |
| YOLO26s (detection, default) | Ultralytics 8.4.218 assets v8.4.0 | `https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26s.pt` (downloaded automatically on first camera start) | AGPL-3.0 | COCO (80 classes; the project uses person, backpack, handbag, suitcase) | 960 | 0.3.1 |
| YOLO26n (detection, faster) | Ultralytics 8.4.218 assets v8.4.0 | `https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26n.pt` (downloaded automatically on first camera start) | AGPL-3.0 | COCO (80 classes; the project uses person, backpack, handbag, suitcase) | 640 | Phase 1 |

| YOLOE-26s airport (optional, trolley and wheelchair) | Ultralytics 8.4.218, YOLOE-26s-seg prompted with fixed class names | `make models-extended` (downloads yoloe-26s-seg.pt and the MobileCLIP2 text encoder into `models/detection/yoloe/`) | AGPL-3.0 | zero-shot; not trained or measured on airport data | 960 | after v1.0 |

Because Ultralytics YOLO is AGPL-3.0, AeroVision 3D is licensed AGPL-3.0 as well (see `LICENSE`).
