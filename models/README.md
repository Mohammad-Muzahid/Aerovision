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
