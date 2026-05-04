"""Quick test for URL opening without interactive prompts."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from jarvis.config import JarvisConfig
from jarvis.orchestrator import JarvisOrchestrator


def main():
    print("=" * 70)
    print("TEST: URL Opening - Quick Test")
    print("=" * 70)

    config = JarvisConfig()
    jarvis = JarvisOrchestrator(config)

    test_queries = [
        "abre netflix en chrome",
        "abre youtube en brave",
        "open github in firefox",
    ]

    for query in test_queries:
        print(f"\n🧑 Usuario: {query}")
        print("-" * 70)

        # Test intent detection
        intent = jarvis._detect_intent(query)
        print(f"✓ Intent: {intent['type']} -> {intent['params'].get('tool')}")

        # Test parameter extraction
        params = jarvis._extract_tool_params("open_application", query)
        print(f"✓ Browser: {params.get('app_name')}")
        print(f"✓ Site: {params.get('site_name')}")

        # Test full query (will actually open browser)
        response = jarvis.process_query(query, add_to_memory=False)

        if response['success']:
            print(f"✅ SUCCESS: {response['answer']}")
        else:
            print(f"❌ ERROR: {response['answer']}")

    print()
    print("=" * 70)
    print("[OK] URL OPENING TEST COMPLETED")
    print("=" * 70)
    print("\nNOTA: Verifica que se hayan abierto las ventanas con:")
    print("  - Netflix en Chrome")
    print("  - YouTube en Brave")
    print("  - GitHub en Firefox")


if __name__ == "__main__":
    main()
