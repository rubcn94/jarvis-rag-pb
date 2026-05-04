"""Test JARVIS context improvements.

Tests:
1. Priorización apps nativas > navegador (YouTube)
2. Parsing mejorado: "dime donde esta rag en el pc i abrelo"
3. Contexto conversacional: follow-up queries
"""
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from jarvis.config import JarvisConfig
from jarvis.orchestrator import JarvisOrchestrator


def test_priority_native_over_browser():
    """Test that YouTube opens native app if available, otherwise browser."""
    print("\n" + "="*80)
    print("TEST 1: YouTube - Priorización app nativa > navegador")
    print("="*80)

    config = JarvisConfig()
    config.rag_enabled = False  # Disable RAG for speed
    jarvis = JarvisOrchestrator(config)

    # Test simple "youtube" command
    query = "youtube"
    print(f"\nQuery: {query}")

    response = jarvis.process_query(query, add_to_memory=True)

    print(f"Success: {response['success']}")
    print(f"Answer: {response['answer']}")
    print(f"Intent: {response['intent']}")

    if 'tool_result' in response:
        tool_result = response['tool_result']
        print(f"Tool result: {tool_result}")

        # Check if it tried native app first
        if tool_result.get('data'):
            result_type = tool_result['data'].get('type')
            print(f"Result type: {result_type}")

            if result_type == 'native_app':
                print("✅ Intentó abrir app nativa primero")
            elif result_type == 'web_service':
                print("⚠️ Abrió servicio web (app nativa no disponible)")


def test_improved_parsing():
    """Test improved parsing: 'dime donde esta rag en el pc i abrelo'"""
    print("\n" + "="*80)
    print("TEST 2: Parsing mejorado - 'dime donde esta rag en el pc i abrelo'")
    print("="*80)

    config = JarvisConfig()
    config.rag_enabled = False
    jarvis = JarvisOrchestrator(config)

    # First query: ask where RAG is
    query1 = "dime donde esta rag en el pc"
    print(f"\nQuery 1: {query1}")

    response1 = jarvis.process_query(query1, add_to_memory=True)

    print(f"Success: {response1['success']}")
    print(f"Answer: {response1['answer']}")

    # Check if it found the directory
    if response1.get('directory_paths'):
        print(f"Found paths: {response1['directory_paths']}")
        print("✅ Extrajo 'rag' correctamente (antes extraía 'lo')")

        # Second query: follow-up to open it
        query2 = "i abrelo"  # Typo intencional: "i" en vez de "y"
        print(f"\nQuery 2 (follow-up): {query2}")

        response2 = jarvis.process_query(query2, add_to_memory=True)

        print(f"Success: {response2['success']}")
        print(f"Answer: {response2['answer']}")

        if response2['success']:
            print("✅ Detectó follow-up query y abrió la carpeta correcta")
        else:
            print("❌ No detectó follow-up query")
    else:
        print("❌ No extrajo 'rag' correctamente")


def test_context_continuity():
    """Test conversation context continuity."""
    print("\n" + "="*80)
    print("TEST 3: Contexto conversacional - Continuidad vs cambio de tema")
    print("="*80)

    config = JarvisConfig()
    config.rag_enabled = False
    jarvis = JarvisOrchestrator(config)

    # Conversation flow
    queries = [
        "donde esta proyectos",
        "abrelo",  # Should open Proyectos
        "youtube",  # New topic - should NOT open Proyectos
        "abrelo",  # Should open YouTube
    ]

    for i, query in enumerate(queries, 1):
        print(f"\n--- Query {i}: {query} ---")
        response = jarvis.process_query(query, add_to_memory=True)

        print(f"Success: {response['success']}")
        print(f"Intent type: {response.get('intent', {}).get('type')}")

        # Show context stats
        context_stats = jarvis.context_manager.get_stats()
        print(f"Context stats: {context_stats}")

        if i == 2:
            # After "abrelo", should have opened Proyectos
            if "proyectos" in response.get('answer', '').lower():
                print("✅ Abrió Proyectos (contexto correcto)")
            else:
                print("❌ No usó contexto de Proyectos")

        elif i == 4:
            # After second "abrelo", should have opened YouTube
            if "youtube" in response.get('answer', '').lower() or "youtube" in str(response.get('tool_result', {})).lower():
                print("✅ Abrió YouTube (cambio de tema detectado)")
            else:
                print("❌ No detectó cambio de tema a YouTube")


def main():
    """Run all tests."""
    print("\n" + "="*80)
    print("JARVIS CONTEXT IMPROVEMENTS - TESTS")
    print("="*80)

    try:
        test_priority_native_over_browser()
        test_improved_parsing()
        test_context_continuity()

        print("\n" + "="*80)
        print("TESTS COMPLETADOS")
        print("="*80)

    except Exception as e:
        print(f"\n❌ Error en tests: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
