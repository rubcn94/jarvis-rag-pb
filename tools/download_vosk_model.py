"""Download and extract Vosk model for wake word detection.

Downloads vosk-model-small-es-0.42 (~40MB) from alphacephei.com
and extracts it to models/ directory.
"""
import os
import sys
import zipfile
from pathlib import Path
from urllib.request import urlretrieve

# Fix Windows console encoding
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

MODEL_URL = "https://alphacephei.com/vosk/models/vosk-model-small-es-0.42.zip"
MODEL_NAME = "vosk-model-small-es-0.42"
# Use project root models/ directory (parent of tools/)
MODELS_DIR = Path(__file__).parent.parent / "models"
MODEL_PATH = MODELS_DIR / MODEL_NAME
ZIP_PATH = MODELS_DIR / f"{MODEL_NAME}.zip"


def download_with_progress(url: str, output_path: Path):
    """Download file with progress bar."""
    print(f"Downloading {url}...")
    print(f"Target: {output_path}")

    def report_progress(block_num, block_size, total_size):
        downloaded = block_num * block_size
        percent = min(100, (downloaded / total_size) * 100)
        bar_length = 50
        filled = int(bar_length * downloaded / total_size)
        bar = '█' * filled + '-' * (bar_length - filled)

        mb_downloaded = downloaded / (1024 * 1024)
        mb_total = total_size / (1024 * 1024)

        print(f'\r[{bar}] {percent:.1f}% ({mb_downloaded:.1f}/{mb_total:.1f} MB)', end='')

    urlretrieve(url, output_path, reporthook=report_progress)
    print()  # New line after progress


def main():
    """Download and extract Vosk model."""
    print("=" * 60)
    print("Vosk Model Downloader")
    print("=" * 60)
    print()

    # Check if already exists
    if MODEL_PATH.exists():
        print(f"✓ Model already exists: {MODEL_PATH}")
        print()
        choice = input("Re-download? [y/N]: ").strip().lower()
        if choice != 'y':
            print("Aborted")
            return 0

    # Create models directory
    MODELS_DIR.mkdir(exist_ok=True)
    print(f"✓ Models directory: {MODELS_DIR}")

    # Download
    try:
        download_with_progress(MODEL_URL, ZIP_PATH)
        print(f"✓ Downloaded: {ZIP_PATH}")
    except Exception as e:
        print(f"\n✗ Download failed: {e}")
        print("\nManual download:")
        print(f"  1. Go to: {MODEL_URL}")
        print(f"  2. Save to: {ZIP_PATH}")
        print(f"  3. Run this script again")
        return 1

    # Extract
    print()
    print("Extracting...")
    try:
        with zipfile.ZipFile(ZIP_PATH, 'r') as zip_ref:
            zip_ref.extractall(MODELS_DIR)
        print(f"✓ Extracted to: {MODELS_DIR}")
    except Exception as e:
        print(f"✗ Extraction failed: {e}")
        return 1

    # Verify
    if MODEL_PATH.exists():
        print()
        print("=" * 60)
        print("✓ SUCCESS")
        print("=" * 60)
        print(f"Model path: {MODEL_PATH}")
        print()
        print("Next steps:")
        print(f"  python jarvis_voice_daemon.py --engine vosk --model-path models/{MODEL_NAME}")
        print()
    else:
        print(f"\n✗ Model not found after extraction: {MODEL_PATH}")
        return 1

    # Cleanup
    print("Cleaning up...")
    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
        print(f"✓ Deleted: {ZIP_PATH}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
