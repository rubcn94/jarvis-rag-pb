"""Test full execution of compound commands."""

import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(__file__))

from jarvis.orchestrator import JarvisOrchestrator
from jarvis.config import JarvisConfig

def test_full_execution():
    """Test full execution including _handle_compound_command."""

    # Initialize orchestrator
    config = JarvisConfig()
    config.tts_enabled = False  # Disable TTS for testing
    orchestrator = JarvisOrchestrator(config)

    query = "Abre Youtube y busca Facebook"

    print(f"\n{'='*60}")
    print(f"Testing full execution: {query}")
    print('='*60)

    # Detect intent
    intent = orchestrator._detect_intent(query)
    print(f"Intent type: {intent['type']}")
    print(f"Params: {intent.get('params', {})}")

    # Execute _handle_compound_command directly
    print("\nExecuting _handle_compound_command...")
    try:
        response = orchestrator._handle_compound_command(intent, query)
        print(f"\nResponse:")
        print(f"  Success: {response.get('success')}")
        print(f"  Answer: {response.get('answer')}")
        if 'tool_result' in response:
            print(f"  Tool result: {response['tool_result']}")
    except Exception as e:
        print(f"\nERROR: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_full_execution()
