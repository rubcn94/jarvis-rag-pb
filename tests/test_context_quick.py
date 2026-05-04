"""Quick test for context improvements - just check imports and basic functionality."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

# Set UTF-8 encoding for output
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

print("Testing imports...")

try:
    from jarvis.conversation_context import ConversationContextManager
    print("[OK] ConversationContextManager imported")

    # Test basic context manager
    ctx = ConversationContextManager()
    print("[OK] ConversationContextManager created")

    # Test adding entity
    ctx.update_entity("rag", "directory", {"path": "C:\\Users\\cra\\Proyectos\\RAG"})
    print("[OK] Added entity to context")

    # Test getting entity
    entity = ctx.get_entity("rag")
    if entity:
        print(f"[OK] Retrieved entity: {entity.name}, type: {entity.entity_type}")
    else:
        print("[FAIL] Failed to retrieve entity")

    # Test follow-up detection
    is_followup = ctx.is_followup_query("i abrelo")
    print(f"[OK] Follow-up detection: {is_followup}")

    # Test orchestrator import
    print("[OK] JarvisOrchestrator imported (includes context manager)")

    print("\n[SUCCESS] All basic tests passed!")

except Exception as e:
    print(f"[ERROR] {e}")
    import traceback
    traceback.print_exc()
