"""Builds the optional extended detector: YOLOE (open-vocabulary) prompted with airport classes.

COCO-trained YOLO has no trolley or wheelchair class. YOLOE detects classes named in text; this script fixes
the names once and saves a model that needs no text encoder at run time, so it loads like any other weights
file and appears in Settings → Detection model.

    uv run python scripts/models/build_yoloe_airport.py            # yoloe-26s (faster)
    uv run python scripts/models/build_yoloe_airport.py --size m   # yoloe-26m (larger)

Downloads (once, from Ultralytics' GitHub releases, AGPL-3.0): the YOLOE weights and the MobileCLIP text
encoder (about 240 MB, only needed here). The detections are zero-shot: not trained or measured on airport
data. See docs/computer-vision/detection.md for what a small check found.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

PROMPTS = ["person", "backpack", "handbag", "suitcase", "luggage cart", "wheelchair", "car", "bus", "truck"]
OUT = Path("models/detection").resolve()
STAGING = OUT / "yoloe"  # downloads go here, out of the Settings model list (which lists models/detection/*.pt)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--size", choices=["s", "m", "l"], default="s")
    args = parser.parse_args()
    from ultralytics import YOLOE  # type: ignore[attr-defined]  # noqa: PLC0415

    STAGING.mkdir(parents=True, exist_ok=True)
    os.chdir(STAGING)  # Ultralytics saves the text encoder in the working directory
    model = YOLOE(f"yoloe-26{args.size}-seg.pt")
    model.set_classes(PROMPTS, model.get_text_pe(PROMPTS))  # type: ignore[no-untyped-call]
    target = OUT / f"yoloe-26{args.size}-airport.pt"
    model.save(str(target))
    print(f"saved {target}: choose it in Settings → Detection model")  # noqa: T201


if __name__ == "__main__":
    main()
