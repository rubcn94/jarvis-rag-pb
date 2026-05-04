"""Test rápido para git update con multi-repo."""

import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from jarvis.orchestrator import JarvisOrchestrator


def test_git_update_path_extraction():
    """Test que se extrae correctamente el path de queries."""

    orchestrator = JarvisOrchestrator()

    test_cases = [
        {
            "query": "actualiza todas las repos de C:\\Users\\cra\\Proyectos",
            "expected_path": "C:\\Users\\cra\\Proyectos",
            "expected_multi": True
        },
        {
            "query": "actualiza rag",
            "expected_alias": "rag",
            "expected_multi": False
        },
        {
            "query": "git pull de proyectos",
            "expected_alias": "proyectos",
            "expected_multi": False
        }
    ]

    print("\n=== Testing git_update Path Extraction ===\n")

    for i, test in enumerate(test_cases, 1):
        query = test["query"]
        print(f"Test {i}: '{query}'")

        # Extract intent
        intent = orchestrator._detect_intent(query)

        if intent.get("type") == "tool_execution" and intent["params"]["tool"] == "git_update":
            # Extract params
            params = orchestrator._extract_tool_params("git_update", query, intent)

            print(f"  multi_repo: {params.get('multi_repo')}")
            print(f"  repo_path: {params.get('repo_path')}")

            # Validate
            if "expected_multi" in test:
                if params.get('multi_repo') == test["expected_multi"]:
                    print("  [OK] multi_repo detected correctly")
                else:
                    print(f"  [FAIL] Expected multi_repo={test['expected_multi']}, got {params.get('multi_repo')}")

            if "expected_path" in test:
                if params.get('repo_path') == test["expected_path"]:
                    print("  [OK] Full path extracted correctly")
                else:
                    print(f"  [FAIL] Expected path={test['expected_path']}, got {params.get('repo_path')}")
        else:
            print(f"  [FAIL] Intent not detected as git_update: {intent}")

        print()


if __name__ == "__main__":
    test_git_update_path_extraction()
