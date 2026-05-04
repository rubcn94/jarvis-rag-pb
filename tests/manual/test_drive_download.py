"""Test Drive Bulk Download Tool."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from jarvis.config import JarvisConfig
from jarvis.orchestrator import JarvisOrchestrator


def test_drive_download_tool():
    """Test that drive_bulk_download tool is registered."""
    print("=" * 70)
    print("TEST: Drive Bulk Download Tool")
    print("=" * 70)

    config = JarvisConfig()
    jarvis = JarvisOrchestrator(config)

    # Check if tool is registered
    available_tools = jarvis.tool_registry.list_tools()
    print(f"\n[INFO] Total tools registered: {len(available_tools)}")

    # Find drive_bulk_download
    if 'drive_bulk_download' in available_tools:
        print(f"\n✅ Tool 'drive_bulk_download' encontrada")

        # Get tool details
        tool_obj = jarvis.tool_registry.get_tool('drive_bulk_download')
        if tool_obj:
            print(f"   Descripción: {tool_obj.description}")
            print(f"   Categoría: {tool_obj.category}")
            print(f"   Parámetros: {len(tool_obj.parameters)}")
            for param in tool_obj.parameters:
                print(f"     - {param.name}: {param.description}")
    else:
        print(f"\n❌ Tool 'drive_bulk_download' NO encontrada")
        print("\nHerramientas disponibles:")
        for tool_name in available_tools:
            print(f"  - {tool_name}")
        return False

    print("\n" + "=" * 70)
    print("[OK] TEST PASSED - Herramienta registrada correctamente")
    print("=" * 70)
    return True


if __name__ == "__main__":
    try:
        success = test_drive_download_tool()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"\n[ERROR] Test failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
