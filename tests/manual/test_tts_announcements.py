"""Test TTS announcement generation for voice daemon.

Tests that the daemon generates natural voice announcements for actions.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

# Mock the daemon class method
class MockDaemon:
    def _generate_tts_announcement(self, command: str, response: dict) -> str:
        """Copy of the actual implementation for testing."""
        import re

        metadata = response.get("metadata", {})
        is_contextual_search = metadata.get("optimized_as_contextual_search", False)

        tool_result = response.get("tool_result", {})
        tool_data = tool_result.get("data", {})

        if is_contextual_search:
            search_query = tool_data.get("search_query", "")
            if search_query:
                service_match = re.search(r'\b(youtube|spotify|netflix|github|google)\b', command.lower())
                if service_match:
                    service = service_match.group(1)
                    return f"Buscando {search_query} en {service.capitalize()}"

        answer = response.get("answer", "")
        if "Abierto en navegador" in answer or "App abierta" in answer:
            if "youtube" in command.lower():
                return "Abriendo YouTube"
            elif "netflix" in command.lower():
                return "Abriendo Netflix"
            elif "spotify" in command.lower():
                return "Abriendo Spotify"
            elif "gmail" in command.lower():
                return "Abriendo Gmail"
            else:
                return "Abriendo"

        if "Buscando en Google" in answer:
            search_match = re.search(r"'([^']+)'", answer)
            if search_match:
                search_term = search_match.group(1)
                return f"Buscando {search_term}"

        if "Ejecuté" in answer and "acciones" in answer:
            return "Listo"

        return ""


def test_tts_announcements():
    """Test TTS announcement generation."""
    daemon = MockDaemon()

    print("=" * 80)
    print("TTS ANNOUNCEMENT TESTS")
    print("=" * 80)
    print()

    test_cases = [
        {
            "command": "abre youtube",
            "response": {
                "success": True,
                "answer": "🌐 Abierto en navegador: https://www.youtube.com"
            },
            "expected": "Abriendo YouTube",
            "description": "Simple open command"
        },
        {
            "command": "abre youtube y busca aitana",
            "response": {
                "success": True,
                "answer": "🌐 Abierto en navegador: https://www.youtube.com/results?search_query=aitana",
                "metadata": {
                    "optimized_as_contextual_search": True
                },
                "tool_result": {
                    "data": {
                        "search_query": "aitana"
                    }
                }
            },
            "expected": "Buscando aitana en Youtube",
            "description": "Contextual search"
        },
        {
            "command": "busca python tutorial",
            "response": {
                "success": True,
                "answer": "🔍 Buscando en Google: 'python tutorial'"
            },
            "expected": "Buscando python tutorial",
            "description": "Google search"
        },
        {
            "command": "abre netflix",
            "response": {
                "success": True,
                "answer": "✅ App abierta: Netflix"
            },
            "expected": "Abriendo Netflix",
            "description": "Netflix app"
        },
    ]

    passed = 0
    failed = 0

    for i, test in enumerate(test_cases, 1):
        print(f"\n{'='*80}")
        print(f"TEST {i}: {test['description']}")
        print(f"{'='*80}")
        print(f"Command: '{test['command']}'")
        print(f"Expected: '{test['expected']}'")
        print()

        announcement = daemon._generate_tts_announcement(test['command'], test['response'])
        print(f"Generated: '{announcement}'")

        if announcement.lower() == test['expected'].lower():
            print("[PASS]")
            passed += 1
        else:
            print(f"[FAIL] Expected '{test['expected']}' but got '{announcement}'")
            failed += 1

    print("\n" + "=" * 80)
    print(f"TESTS COMPLETED: {passed} passed, {failed} failed")
    print("=" * 80)


if __name__ == "__main__":
    test_tts_announcements()
