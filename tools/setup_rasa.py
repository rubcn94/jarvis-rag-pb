#!/usr/bin/env python3
"""Setup script for Rasa NLU integration in JARVIS."""

import subprocess
import sys
from pathlib import Path


def main():
    """Setup Rasa NLU."""
    print("=== JARVIS Rasa NLU Setup ===\n")

    # 1. Install Rasa
    print("[1/3] Installing Rasa...")
    try:
        subprocess.run([sys.executable, "-m", "pip", "install", "rasa"], check=True)
        print("✅ Rasa installed successfully\n")
    except subprocess.CalledProcessError:
        print("❌ Failed to install Rasa")
        return False

    # 2. Verify installation
    print("[2/3] Verifying installation...")
    try:
        result = subprocess.run(["rasa", "--version"], capture_output=True, text=True)
        print(f"✅ Rasa version: {result.stdout.strip()}\n")
    except FileNotFoundError:
        print("❌ Rasa command not found. Try restarting terminal.")
        return False

    # 3. Train model
    print("[3/3] Training initial model...")
    print("This will take 5-10 minutes (first time only)...")

    rasa_dir = Path(__file__).parent / "rasa"
    try:
        subprocess.run(
            ["rasa", "train", "nlu"],
            cwd=str(rasa_dir),
            check=True
        )
        print("\n✅ Model trained successfully!")
    except subprocess.CalledProcessError:
        print("❌ Training failed. Check rasa/config.yml")
        return False

    print("\n" + "="*50)
    print("🎉 Rasa NLU Setup Complete!")
    print("="*50)
    print("\nNext steps:")
    print("1. Test the model:")
    print("   rasa shell nlu")
    print("\n2. Try examples:")
    print("   - actualiza git de rag")
    print("   - donde está gymtracker")
    print("   - abre brave")
    print("\n3. Read documentation:")
    print("   RASA_NLU_GUIDE.md")

    return True


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
