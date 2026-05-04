"""Test invalid query detection and rejection.

Tests that nonsensical queries are rejected instead of opening Google search.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from jarvis.config import JarvisConfig
from jarvis.orchestrator import JarvisOrchestrator


def test_invalid_queries():
    """Test that gibberish/nonsense queries are rejected."""
    config = JarvisConfig()
    jarvis = JarvisOrchestrator(config)

    print("=" * 80)
    print("INVALID QUERY DETECTION TESTS")
    print("=" * 80)
    print()

    test_cases = [
        {
            "query": "jamboree youtube y mujer gitana",
            "expected": "reject",
            "description": "Multiple unrelated concepts (gibberish)"
        },
        {
            "query": "xzqwtrf",
            "expected": "reject",
            "description": "Random consonants (gibberish)"
        },
        {
            "query": "abre youtube",
            "expected": "accept",
            "description": "Valid command (should work)"
        },
        {
            "query": "busca python tutorial",
            "expected": "accept",
            "description": "Valid search (should work)"
        },
        {
            "query": "abre netflix y cierra todo y busca algo",
            "expected": "reject",
            "description": "Too many conflicting commands (nonsense)"
        },
    ]

    for i, test in enumerate(test_cases, 1):
        print(f"\n{'='*80}")
        print(f"TEST {i}: {test['description']}")
        print(f"{'='*80}")
        print(f"Query: '{test['query']}'")
        print(f"Expected: {test['expected']}")
        print()

        try:
            response = jarvis.process_query(test['query'])

            success = response.get('success', False)
            answer = response.get('answer', '')

            print(f"Success: {success}")
            print(f"Answer: {answer}")

            # Check if query was rejected (either via tool_result or metadata)
            tool_result = response.get('tool_result', {})
            metadata = response.get('metadata', {})
            is_invalid = (
                tool_result.get('data', {}).get('invalid_query', False) or
                metadata.get('invalid_compound', False)
            )

            if test['expected'] == 'reject':
                if not success:
                    print("✅ PASS: Query correctly rejected")
                else:
                    print("❌ FAIL: Query should have been rejected but wasn't")
            elif test['expected'] == 'accept':
                if success or not is_invalid:
                    print("✅ PASS: Valid query accepted")
                else:
                    print("❌ FAIL: Valid query was incorrectly rejected")

        except Exception as e:
            print(f"❌ ERROR: {e}")
            import traceback
            traceback.print_exc()

    print("\n" + "=" * 80)
    print("TESTS COMPLETED")
    print("=" * 80)


if __name__ == "__main__":
    test_invalid_queries()
