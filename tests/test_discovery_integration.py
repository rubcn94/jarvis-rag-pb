"""Test rápido para verificar ApplicationRegistry y PathIndexer integrados."""

import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from jarvis.discovery.app_registry import ApplicationRegistry
from jarvis.discovery.path_indexer import PathIndexer


def test_application_registry():
    """Test ApplicationRegistry auto-discovery."""
    print("\n=== Testing ApplicationRegistry ===")

    registry = ApplicationRegistry()
    apps = registry.discover_applications()

    print(f"[OK] Discovered {len(apps)} applications")

    # Test find_app
    test_apps = ['brave', 'chrome', 'code', 'spotify', 'discord']
    for app_name in test_apps:
        result = registry.find_app(app_name)
        if result:
            print(f"[OK] Found {app_name}: {result[0]}")
        else:
            print(f"[--] {app_name} not found (might not be installed)")

    # Show stats
    stats = registry.get_stats()
    print(f"\nStats: {stats['total_apps']} apps, {stats['total_paths']} paths, cached={stats['cached']}")


def test_path_indexer():
    """Test PathIndexer filesystem indexing."""
    print("\n=== Testing PathIndexer ===")

    indexer = PathIndexer(max_depth=3)  # Limit depth for quick test

    # Check if index exists
    stats_before = indexer.get_stats()
    print(f"Index stats: {stats_before['total_names']} names, {stats_before['total_paths']} paths")

    if stats_before['total_names'] == 0:
        print("No cached index, indexing synchronously (may take ~30s)...")
        indexer.index_filesystem(background=False, force_refresh=True)
        stats_after = indexer.get_stats()
        print(f"Indexed: {stats_after['total_names']} names, {stats_after['total_paths']} paths")

    # Test find_directory
    test_dirs = ['RAG', 'Proyectos', 'Desktop', 'Documents']
    for dir_name in test_dirs:
        results = indexer.find_directory(dir_name, max_results=3)
        if results:
            print(f"[OK] Found '{dir_name}': {len(results)} match(es)")
            for r in results[:2]:  # Show first 2
                print(f"  - {r}")
        else:
            print(f"[--] '{dir_name}' not found in index")


def test_integration():
    """Test that tools can use discovery modules."""
    print("\n=== Testing Tool Integration ===")

    try:
        from jarvis.tools.builtin.directory_search_tool import FindDirectoryTool
        from jarvis.tools.builtin.smart_launcher_tool import SmartLauncherTool

        # Test SmartLauncher initialization
        launcher = SmartLauncherTool()
        print("[OK] SmartLauncherTool initialized with app_registry")

        # Test FindDirectory initialization
        finder = FindDirectoryTool()
        print("[OK] FindDirectoryTool initialized with path_indexer")

        # Test finding a directory
        result = finder.execute(directory_name="RAG", max_results=3)
        if result.success:
            print(f"[OK] find_directory('RAG') returned {result.data.get('count')} results via {result.data.get('source')}")
            for match in result.data.get('matches', [])[:2]:
                print(f"  - {match}")
        else:
            print(f"[FAIL] find_directory failed: {result.error}")

    except Exception as e:
        print(f"[FAIL] Integration test failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    print("JARVIS Discovery System Integration Test")
    print("=" * 60)

    test_application_registry()
    test_path_indexer()
    test_integration()

    print("\n" + "=" * 60)
    print("Discovery integration test complete!")
