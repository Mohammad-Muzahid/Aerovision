"""One lock around every model call on the accelerator.

PyTorch's MPS backend is not safe to drive from several threads at once, so detection (all cameras) and Re-ID
embedding share this lock. Capture, drawing and encoding still run in parallel.
"""

import threading

INFERENCE_LOCK = threading.Lock()
