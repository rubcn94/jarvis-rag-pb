"""Test para ScopedContextManager - Separación de contextos."""

import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from jarvis.context import ContextScope, ScopedContextManager


def test_scope_separation():
    """Test que los scopes están separados correctamente."""
    print("\n=== Testing Context Scope Separation ===\n")

    manager = ScopedContextManager()

    # Test 1: Añadir "rag" en diferentes scopes
    print("Test 1: Same entity name in different scopes")

    # NAVIGATION: Usuario busca carpeta "rag"
    manager.update_entity(
        scope=ContextScope.NAVIGATION,
        name="rag",
        entity_type="directory",
        metadata={"path": "C:\\Users\\cra\\Proyectos\\RAG"}
    )

    # GIT: Usuario hace operación git en "rag"
    manager.update_entity(
        scope=ContextScope.GIT,
        name="rag",
        entity_type="repository",
        metadata={"last_commit": "abc123", "branch": "main"}
    )

    # RAG: Usuario busca documentos sobre "rag"
    manager.update_entity(
        scope=ContextScope.RAG,
        name="rag",
        entity_type="search_query",
        metadata={"results_count": 5}
    )

    # Verificar que cada scope tiene su propia entidad "rag"
    nav_rag = manager.get_entity(ContextScope.NAVIGATION, "rag")
    git_rag = manager.get_entity(ContextScope.GIT, "rag")
    rag_rag = manager.get_entity(ContextScope.RAG, "rag")

    if nav_rag and nav_rag.entity_type == "directory":
        print("  [OK] NAVIGATION: 'rag' is directory")
    else:
        print(f"  [FAIL] NAVIGATION: Expected directory, got {nav_rag.entity_type if nav_rag else None}")

    if git_rag and git_rag.entity_type == "repository":
        print("  [OK] GIT: 'rag' is repository")
    else:
        print(f"  [FAIL] GIT: Expected repository, got {git_rag.entity_type if git_rag else None}")

    if rag_rag and rag_rag.entity_type == "search_query":
        print("  [OK] RAG: 'rag' is search_query")
    else:
        print(f"  [FAIL] RAG: Expected search_query, got {rag_rag.entity_type if rag_rag else None}")

    print()


def test_most_recent_entity():
    """Test get_most_recent_entity en scope específico."""
    print("Test 2: Most recent entity per scope")

    manager = ScopedContextManager()

    # Añadir varias entidades en NAVIGATION
    manager.update_entity(ContextScope.NAVIGATION, "proyectos", "directory", {})
    manager.update_entity(ContextScope.NAVIGATION, "desktop", "directory", {})
    manager.update_entity(ContextScope.NAVIGATION, "documents", "directory", {})

    # Añadir entidades en GIT
    manager.update_entity(ContextScope.GIT, "rag", "repository", {})
    manager.update_entity(ContextScope.GIT, "gymtracker", "repository", {})

    # Get most recent
    recent_nav = manager.get_most_recent_entity(ContextScope.NAVIGATION)
    recent_git = manager.get_most_recent_entity(ContextScope.GIT)

    if recent_nav and recent_nav.name == "documents":
        print("  [OK] Most recent NAVIGATION: documents")
    else:
        print(f"  [FAIL] Expected documents, got {recent_nav.name if recent_nav else None}")

    if recent_git and recent_git.name == "gymtracker":
        print("  [OK] Most recent GIT: gymtracker")
    else:
        print(f"  [FAIL] Expected gymtracker, got {recent_git.name if recent_git else None}")

    print()


def test_followup_detection():
    """Test detección de follow-up queries por scope."""
    print("Test 3: Follow-up query detection")

    manager = ScopedContextManager()

    # Usuario acaba de buscar "rag" en NAVIGATION
    manager.update_entity(ContextScope.NAVIGATION, "rag", "directory", {"path": "C:\\Proyectos\\RAG"})

    # Follow-up query: "ábrelo"
    is_followup = manager.is_followup_query("ábrelo", scope=ContextScope.NAVIGATION)
    followup_entity = manager.get_followup_entity("ábrelo", scope=ContextScope.NAVIGATION)

    if is_followup:
        print("  [OK] Detected 'abrelo' as follow-up query")
    else:
        print("  [FAIL] Did not detect follow-up query")

    if followup_entity and followup_entity.name == "rag":
        print(f"  [OK] Resolved follow-up to entity: {followup_entity.name}")
    else:
        print(f"  [FAIL] Expected 'rag', got {followup_entity.name if followup_entity else None}")

    print()


def test_stats():
    """Test estadísticas por scope."""
    print("Test 4: Statistics per scope")

    manager = ScopedContextManager()

    # Poblar scopes
    manager.update_entity(ContextScope.NAVIGATION, "rag", "directory", {})
    manager.update_entity(ContextScope.NAVIGATION, "proyectos", "directory", {})
    manager.update_entity(ContextScope.GIT, "rag", "repository", {})
    manager.update_entity(ContextScope.APPLICATION, "brave", "browser", {})

    stats = manager.get_stats()

    print("  Stats:")
    for scope, scope_stats in stats.items():
        print(f"    {scope}: {scope_stats['entity_count']} entities")

    if stats["navigation"]["entity_count"] == 2:
        print("  [OK] NAVIGATION has 2 entities")
    else:
        print(f"  [FAIL] Expected 2, got {stats['navigation']['entity_count']}")

    if stats["git"]["entity_count"] == 1:
        print("  [OK] GIT has 1 entity")
    else:
        print(f"  [FAIL] Expected 1, got {stats['git']['entity_count']}")

    print()


if __name__ == "__main__":
    print("ScopedContextManager Integration Test")
    print("=" * 60)

    test_scope_separation()
    test_most_recent_entity()
    test_followup_detection()
    test_stats()

    print("=" * 60)
    print("All scoped context tests complete!")
