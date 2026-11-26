# Runbook: pipeline slow or delayed video

**Symptom:** Processed FPS well below camera FPS, "Capture to screen" above about 150 ms, or many skipped
frames on the camera wall on the **Command Centre** / **Model Performance**.

## Check first
1. **Model Performance → Live cameras**: model time per frame and detect + track time.
2. **Command Centre → GPU utilisation**: near 100 % means the GPU is the limit.
3. How many cameras are live? All cameras share one GPU; inference runs one frame at a time.

## Fix, cheapest first
- Fewer or lower-resolution cameras (IP Webcam: choose 720p).
- Smaller input size: `AEROVISION_DETECTION_IMAGE_SIZE=640` (faster, finds fewer small bags).
- Smaller model: `AEROVISION_MODEL_WEIGHTS=models/detection/yolo26n.pt`.
- Check the latest `make benchmark` results to pick a model and size that fit the camera count.
- Close other GPU-heavy apps (the GPU figure includes the display and every app).

Skipped frames are by design: each camera keeps only its newest frame, so video stays live instead of lagging.
