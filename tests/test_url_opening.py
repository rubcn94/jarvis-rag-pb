"""Test URL opening in browsers.

Tests that JARVIS can open websites in specific browsers.
"""
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from jarvis.config import JarvisConfig
from jarvis.orchestrator import JarvisOrchestrator


def test_url_opening_detection():
    """Test that URL opening commands are detected correctly."""
    print("=" * 70)
    print("TEST: URL Opening - Intent Detection")
    print("=" * 70)

    config = JarvisConfig()
    jarvis = JarvisOrchestrator(config)

    test_queries = [
        "abre netflix en chrome",
        "abre youtube en brave",
        "abre github en firefox",
        "open spotify in edge"
    ]

    for query in test_queries:
        print(f"\n🧑 Usuario: {query}")
        print("-" * 70)

        # Detect intent
        intent = jarvis._detect_intent(query)
        print(f"Intent type: {intent['type']}")
        print(f"Tool: {intent['params'].get('tool')}")

        is_open_app = (
            intent['type'] == 'tool_execution' and
            intent['params'].get('tool') == 'open_application'
        )

        if is_open_app:
            print("✅ Correctly detected as open_application")
        else:
            print("❌ Not detected as open_application")

    print()


def test_parameter_extraction():
    """Test parameter extraction for URL opening."""
    print("=" * 70)
    print("TEST: URL Opening - Parameter Extraction")
    print("=" * 70)

    config = JarvisConfig()
    jarvis = JarvisOrchestrator(config)

    test_cases = [
        ("abre netflix en chrome", "chrome", "netflix"),
        ("abre youtube en brave", "brave", "youtube"),
        ("open github in firefox", "firefox", "github"),
    ]

    for query, expected_browser, expected_site in test_cases:
        print(f"\n🧑 Usuario: {query}")
        print("-" * 70)

        intent = jarvis._detect_intent(query)
        params = jarvis._extract_tool_params("open_application", query)

        print(f"Extracted params: {params}")

        browser = params.get('app_name')
        site = params.get('site_name')

        print(f"Browser: {browser} (expected: {expected_browser})")
        print(f"Site: {site} (expected: {expected_site})")

        browser_correct = browser == expected_browser
        site_correct = site == expected_site

        if browser_correct and site_correct:
            print("✅ CORRECTO: Extracción de parámetros funciona")
        else:
            print(f"❌ ERROR: Browser={browser_correct}, Site={site_correct}")

    print()


def test_url_resolution():
    """Test URL resolution from site names.

    Note: We test this indirectly through tool execution since
    we can't access the tool instance directly.
    """
    print("=" * 70)
    print("TEST: URL Opening - URL Resolution (via tool execution)")
    print("=" * 70)

    config = JarvisConfig()
    jarvis = JarvisOrchestrator(config)

    test_cases = [
        ("netflix", "Should resolve to https://www.netflix.com"),
        ("youtube", "Should resolve to https://www.youtube.com"),
        ("github", "Should resolve to https://github.com"),
    ]

    for site_name, description in test_cases:
        print(f"\nSite: {site_name}")
        print(f"Expected: {description}")

        # Test via tool execution
        result = jarvis.tool_registry.execute_tool(
            "open_application",
            app_name="chrome",
            site_name=site_name
        )

        if result.success:
            print("✅ CORRECTO: Tool executed successfully")
            print(f"   Site data: {result.data.get('site')}")
        else:
            print(f"❌ ERROR: {result.error}")

    print()


def test_full_url_opening():
    """Test full URL opening flow (end-to-end)."""
    print("=" * 70)
    print("TEST: URL Opening - Full Flow (E2E)")
    print("=" * 70)

    config = JarvisConfig()
    jarvis = JarvisOrchestrator(config)

    test_queries = [
        "abre netflix en chrome",
        "abre youtube en brave",
    ]

    for query in test_queries:
        print(f"\n🧑 Usuario: {query}")
        print("-" * 70)

        # Execute full query
        response = jarvis.process_query(query, add_to_memory=False)

        print(f"Success: {response['success']}")
        print("\n🤖 JARVIS:")
        print("-" * 70)
        print(response['answer'])
        print("-" * 70)

        if response['success']:
            print("✅ CORRECTO: URL opening succeeded")
        else:
            print("❌ ERROR: URL opening failed")

    print()
    print("NOTA: Verifica que se hayan abierto las ventanas del navegador.")


if __name__ == "__main__":
    print("\n[TEST] URL Opening in Browsers\n")

    try:
        # Test 1: Intent detection
        test_url_opening_detection()

        # Test 2: Parameter extraction
        test_parameter_extraction()

        # Test 3: URL resolution
        test_url_resolution()

        # Test 4: Full flow (will actually open browsers)
        print("\n⚠️  El siguiente test abrirá navegadores reales.")
        print("Presiona Enter para continuar, o Ctrl+C para saltar...")
        input()
        test_full_url_opening()

        print("=" * 70)
        print("[OK] TESTS COMPLETED")
        print("=" * 70)

    except KeyboardInterrupt:
        print("\n\n[SKIPPED] Test interrumpido por el usuario")
    except Exception as e:
        print(f"\n[ERROR] TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
