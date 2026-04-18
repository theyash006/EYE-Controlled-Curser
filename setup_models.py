"""
setup_models.py
===============
Downloads the MediaPipe face_landmarker.task model (≈ 6 MB)
from Google's official CDN and saves it to the assets/ folder.

Run once before first use:
    python setup_models.py
"""

from __future__ import annotations

import sys
import urllib.request
import urllib.error
from pathlib import Path

MODEL_URL  = (
    "https://storage.googleapis.com/mediapipe-models/"
    "face_landmarker/face_landmarker/float16/1/face_landmarker.task"
)
ASSET_DIR  = Path(__file__).parent / "assets"
MODEL_FILE = ASSET_DIR / "face_landmarker.task"


def _progress(block_num: int, block_size: int, total: int) -> None:
    downloaded = block_num * block_size
    if total > 0:
        pct = min(100, downloaded * 100 // total)
        bar = "#" * (pct // 2) + "-" * (50 - pct // 2)
        print(f"\r  [{bar}] {pct:3d}%  {downloaded/1e6:.1f}/{total/1e6:.1f} MB",
              end="", flush=True)


def download() -> None:
    ASSET_DIR.mkdir(parents=True, exist_ok=True)

    if MODEL_FILE.exists():
        print(f"Model already present: {MODEL_FILE}")
        print("Delete the file and re-run if you want to re-download.")
        return

    print(f"Downloading face_landmarker.task from MediaPipe CDN…")
    print(f"  URL:  {MODEL_URL}")
    print(f"  Dest: {MODEL_FILE}\n")

    try:
        urllib.request.urlretrieve(MODEL_URL, MODEL_FILE, reporthook=_progress)
        print(f"\n\nDownload complete — {MODEL_FILE.stat().st_size / 1e6:.1f} MB")
    except urllib.error.URLError as exc:
        print(f"\n\nERROR: Could not download model: {exc}")
        print("Check your internet connection and try again.")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n\nCancelled.")
        if MODEL_FILE.exists():
            MODEL_FILE.unlink()
        sys.exit(1)


if __name__ == "__main__":
    download()
    print("\nSetup complete — run  python main.py  to start the system.")
