"""Test contextual search in compound commands.

Tests the following patterns:
1. "abre youtube y busca aitana" → Search "aitana" IN YouTube
2. "busca aitana y abre youtube" → Search "aitana" IN YouTube (inverted)
3. "abre youtube y busca en google aitana" → Two separate actions

Expected behavior:
- Pattern 1 & 2: Single action (open YouTube with search)
- Pattern 3: Two actions (open YouTube + search in Google)
"""
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from jarvis.config import JarvisConfig
from jarvis.orchestrator import JarvisOrchestrator


def test_contextual_search():
    """Test contextual search patterns."""
    config = JarvisConfig()
    jarvis = JarvisOrchestrator(config)

    print("=" * 80)
    print("CONTEXTUAL SEARCH TESTS")
    print("=" * 80)
    print()

    test_cases = [
        {
            "query": "abre youtube y busca aitana",
            "expected": "contextual",
            "description": "Pattern 1: open then search (should search IN YouTube)"
        },
        {
            "query": "busca aitana y abre youtube",
            "expected": "contextual",
            "description": "Pattern 2: search then open (should search IN YouTube)"
        },
        {
            "query": "abre youtube y busca en google aitana",
            "expected": "separate",
            "description": "Pattern 3: explicit Google search (should be 2 actions)"
        },
        {
            "query": "busca en google aitana y abre youtube",
            "expected": "separate",
            "description": "Pattern 4: explicit Google search inverted (should be 2 actions)"
        },
    ]

    for i, test in enumerate(test_cases, 1):
        print(f"\n{'='*80}")
        print(f"TEST {i}: {test['description']}")
        print(f"{'='*80}")
        print(f"Query: '{test['query']}'")
        print(f"Expected behavior: {test['expected']}")
        print()

        try:
            response = jarvis.process_query(test['query'])

            print(f"Success: {response.get('success')}")
            print(f"Answer: {response.get('answer')}")

            metadata = response.get('metadata', {})
            is_contextual = metadata.get('optimized_as_contextual_search', False)
            is_compound = metadata.get('compound_command', False)

            if test['expected'] == 'contextual':
                if is_contextual:
                    print("✅ PASS: Correctly detected as contextual search")
                else:
                    print("❌ FAIL: Should be contextual search but wasn't")
            elif test['expected'] == 'separate':
                if not is_contextual and is_compound:
                    print("✅ PASS: Correctly executed as separate actions")
                else:
                    print("❌ FAIL: Should be separate actions but was contextual")

        except Exception as e:
            print(f"❌ ERROR: {e}")
            import traceback
            traceback.print_exc()

    print("\n" + "=" * 80)
    print("TESTS COMPLETED")
    print("=" * 80)


if __name__ == "__main__":
    test_contextual_search()
