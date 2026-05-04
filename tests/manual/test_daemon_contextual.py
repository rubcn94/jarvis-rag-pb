"""Test contextual search as if called from voice daemon.

Simulates exactly what the voice daemon does after STT transcription.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from jarvis.config import JarvisConfig
from jarvis.orchestrator import JarvisOrchestrator


def test_daemon_command():
    """Simulate voice daemon executing 'abre youtube y busca aitana'."""
    config = JarvisConfig()
    jarvis = JarvisOrchestrator(config)

    # This is exactly what the daemon receives from STT
    command = "abre youtube y busca aitana"

    print("=" * 80)
    print("DAEMON SIMULATION TEST")
    print("=" * 80)
    print(f"Command from STT: '{command}'")
    print()

    # Execute exactly as daemon does now (after fix)
    response = jarvis.process_query(command)

    print(f"Success: {response.get('success')}")
    print(f"Answer: {response.get('answer')}")
    print()

    metadata = response.get('metadata', {})
    is_contextual = metadata.get('optimized_as_contextual_search', False)

    if is_contextual:
        print("✅ CORRECT: Detected as contextual search (single action)")
    else:
        print("❌ WRONG: Should be contextual but executed as separate actions")

    print()
    print("Expected URL: https://www.youtube.com/results?search_query=aitana")
    print("=" * 80)


if __name__ == "__main__":
    test_daemon_command()
