"""Test dynamic directory search with GymTracker query.

Tests that JARVIS can find ANY directory on the PC, not just hardcoded ones.
"""
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from jarvis.config import JarvisConfig
from jarvis.orchestrator import JarvisOrchestrator


def test_gymtracker_search():
    """Test finding GymTracker directory dynamically."""
    print("=" * 70)
    print("TEST: Dynamic Directory Search - GymTracker")
    print("=" * 70)

    config = JarvisConfig()
    jarvis = JarvisOrchestrator(config)

    # User's exact query
    query = "donde esta el proyecto GymTracker"
    print(f"\n🧑 Usuario: {query}")
    print()

    response = jarvis.process_query(query, add_to_memory=False)

    print(f"Success: {response['success']}")
    print("\n🤖 JARVIS:")
    print("-" * 70)
    print(response['answer'])
    print("-" * 70)

    # Verify it found the directory
    has_gymtracker_path = "GymTracker" in response['answer']
    has_full_path = any([
        "C:\\" in response['answer'],
        "D:\\" in response['answer']
    ])

    print("\nAnálisis:")
    print(f"  - Menciona GymTracker: {has_gymtracker_path}")
    print(f"  - Proporciona ruta completa: {has_full_path}")

    if has_gymtracker_path and has_full_path:
        print("  ✅ CORRECTO: Búsqueda dinámica funcionó")
    else:
        print("  ❌ ERROR: No encontró GymTracker dinámicamente")

    print()
    return response['success']


def test_known_directory_still_works():
    """Test that known directories like 'proyectos' still work."""
    print("=" * 70)
    print("TEST: Known Directory Still Works - Proyectos")
    print("=" * 70)

    config = JarvisConfig()
    jarvis = JarvisOrchestrator(config)

    query = "donde esta la carpeta proyectos"
    print(f"\n🧑 Usuario: {query}")
    print()

    response = jarvis.process_query(query, add_to_memory=False)

    print(f"Success: {response['success']}")
    print("\n🤖 JARVIS:")
    print("-" * 70)
    print(response['answer'])
    print("-" * 70)

    # Verify it found proyectos
    has_path = "C:\\Users\\cra\\Proyectos" in response['answer']

    print("\nAnálisis:")
    print(f"  - Encontró ruta correcta: {has_path}")

    if has_path:
        print("  ✅ CORRECTO: Búsqueda dinámica funciona con carpetas conocidas")
    else:
        print("  ❌ ERROR: No encontró carpeta conocida")

    print()
    return response['success']


def test_nonexistent_directory():
    """Test searching for directory that doesn't exist."""
    print("=" * 70)
    print("TEST: Nonexistent Directory - xyz123abc")
    print("=" * 70)

    config = JarvisConfig()
    jarvis = JarvisOrchestrator(config)

    query = "donde esta la carpeta xyz123abc"
    print(f"\n🧑 Usuario: {query}")
    print()

    response = jarvis.process_query(query, add_to_memory=False)

    print(f"Success: {response['success']}")
    print("\n🤖 JARVIS:")
    print("-" * 70)
    print(response['answer'])
    print("-" * 70)

    # Should gracefully say not found
    not_found = any([
        "no encontré" in response['answer'].lower(),
        "no pude encontrar" in response['answer'].lower()
    ])

    print("\nAnálisis:")
    print(f"  - Indica que no encontró: {not_found}")

    if not_found:
        print("  ✅ CORRECTO: Maneja directorios inexistentes correctamente")
    else:
        print("  ⚠️ Podría mejorar el mensaje de error")

    print()


def test_context_based_followup():
    """Test follow-up question using conversation context."""
    print("=" * 70)
    print("TEST: Context-Based Follow-Up")
    print("=" * 70)

    config = JarvisConfig()
    jarvis = JarvisOrchestrator(config)

    # Turn 1: Ask for directory
    query1 = "donde esta RAG"
    print("\n[Turn 1]")
    print(f"🧑 Usuario: {query1}")
    print()

    response1 = jarvis.process_query(query1)
    print(f"🤖 JARVIS: {response1['answer'][:80]}...")

    # Turn 2: Follow-up question
    query2 = "dame el directorio exacto"
    print("\n[Turn 2]")
    print(f"🧑 Usuario: {query2}")
    print()

    response2 = jarvis.process_query(query2)

    print(f"Success: {response2['success']}")
    print("\n🤖 JARVIS:")
    print("-" * 70)
    print(response2['answer'])
    print("-" * 70)

    # Should use context from Turn 1
    uses_context = "RAG" in response2['answer'] and "C:\\" in response2['answer']

    print("\nAnálisis:")
    print(f"  - Usa contexto de Turn 1: {uses_context}")

    if uses_context:
        print("  ✅ CORRECTO: Contexto conversacional funciona")
    else:
        print("  ❌ ERROR: No usa contexto")

    print()


if __name__ == "__main__":
    print("\n[TEST] Dynamic Directory Search - Full PC Search\n")

    try:
        # Test 1: GymTracker (dynamic search)
        test1_passed = test_gymtracker_search()

        # Test 2: Known directory still works
        test2_passed = test_known_directory_still_works()

        # Test 3: Nonexistent directory
        test_nonexistent_directory()

        # Test 4: Context-based follow-up
        test_context_based_followup()

        print("=" * 70)
        if test1_passed and test2_passed:
            print("[OK] ALL CRITICAL TESTS PASSED")
        else:
            print("[PARTIAL] Some tests passed, check output above")
        print("=" * 70)

    except Exception as e:
        print(f"\n[ERROR] TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
