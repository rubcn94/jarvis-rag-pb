"""Test compound commands functionality."""

import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(__file__))

from jarvis.orchestrator import JarvisOrchestrator
from jarvis.config import JarvisConfig

def test_compound_commands():
    """Test compound command detection and execution."""

    # Initialize orchestrator
    config = JarvisConfig()
    config.tts_enabled = False  # Disable TTS for testing
    orchestrator = JarvisOrchestrator(config)

    test_cases = [
        "abre youtube y busca aitana",
        "abre youtube y netflix",
        "busca facebook",
    ]

    for query in test_cases:
        print(f"\n{'='*60}")
        print(f"Testing: {query}")
        print('='*60)

        # Detect intent
        intent = orchestrator._detect_intent(query)
        print(f"Intent type: {intent['type']}")
        print(f"Params: {intent.get('params', {})}")

        # Process query (without executing)
        # response = orchestrator.process_query(query, use_voice=False)
        # print(f"\nResponse: {response.get('answer', 'N/A')}")

if __name__ == "__main__":
    test_compound_commands()
