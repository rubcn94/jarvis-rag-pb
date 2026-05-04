"""Test that 'busca en google X' searches only X, not 'en google X'."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from jarvis.config import JarvisConfig
from jarvis.orchestrator import JarvisOrchestrator


def test_google_search_cleanup():
    """Test that 'en google' is removed from search query."""
    config = JarvisConfig()
    jarvis = JarvisOrchestrator(config)

    print("=" * 80)
    print("GOOGLE SEARCH CLEANUP TEST")
    print("=" * 80)
    print()

    test_cases = [
        {
            "query": "busca en google aitana",
            "expected_search": "aitana",
            "description": "Simple Google search with 'en google'"
        },
        {
            "query": "busca aitana",
            "expected_search": "aitana",
            "description": "Simple search without 'en google'"
        },
        {
            "query": "search in google python tutorials",
            "expected_search": "python tutorials",
            "description": "English version with 'in google'"
        },
    ]

    for i, test in enumerate(test_cases, 1):
        print(f"\n{'='*80}")
        print(f"TEST {i}: {test['description']}")
        print(f"{'='*80}")
        print(f"Query: '{test['query']}'")
        print(f"Expected search term: '{test['expected_search']}'")
        print()

        try:
            response = jarvis.process_query(test['query'])

            print(f"Success: {response.get('success')}")
            answer = response.get('answer', '')
            print(f"Answer: {answer}")

            # Check if the URL contains the expected search term
            if test['expected_search'] in answer.lower():
                print(f"✅ PASS: Search term '{test['expected_search']}' found in result")
            else:
                print(f"❌ FAIL: Expected '{test['expected_search']}' not found")

            # Check if unwanted "en google" is NOT in the URL
            if "en+google" in answer.lower() or "en%20google" in answer.lower():
                print(f"❌ FAIL: Unwanted 'en google' found in search URL")
            else:
                print(f"✅ PASS: No 'en google' in search URL")

        except Exception as e:
            print(f"❌ ERROR: {e}")
            import traceback
            traceback.print_exc()

    print("\n" + "=" * 80)
    print("TESTS COMPLETED")
    print("=" * 80)


if __name__ == "__main__":
    test_google_search_cleanup()
