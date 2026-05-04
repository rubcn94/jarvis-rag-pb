"""
Simple security tests for JARVIS without pytest dependency.
"""
import sys
import tempfile
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from jarvis.security import AuditLogger, EventType, Permission, PermissionLevel, SecurityManager


def test_deny_list_credentials():
    """Test that credential files are blocked."""
    print("\n[TEST] Deny list - credentials")
    sm = SecurityManager(permission_level=PermissionLevel.ADMIN, use_persistent_audit=False)

    # SSH keys should be denied
    allowed, reason = sm.is_allowed("/path/to/your/project/.ssh/id_rsa", Permission.READ, auto_log=False)
    assert not allowed, "SSH key should be denied"
    assert "credentials" in reason.lower()
    print("  [OK] SSH keys blocked")

    # Environment files should be denied
    allowed, reason = sm.is_allowed("/path/to/your/project/project/.env", Permission.READ, auto_log=False)
    assert not allowed, ".env should be denied"
    print("  [OK] .env files blocked")

    print("  PASS")


def test_deny_list_browsers():
    """Test that browser data is blocked."""
    print("\n[TEST] Deny list - browser data")
    sm = SecurityManager(use_persistent_audit=False)

    # Chrome cookies
    allowed, reason = sm.is_allowed(
        "/path/to/your/project/AppData/Local/Google/Chrome/User Data/Default/Cookies",
        Permission.READ,
        auto_log=False
    )
    assert not allowed, "Chrome cookies should be denied"
    print("  [OK] Chrome cookies blocked")

    # Firefox logins
    allowed, reason = sm.is_allowed(
        "/path/to/your/project/AppData/Roaming/Mozilla/Firefox/Profiles/xxx/logins.json",
        Permission.READ,
        auto_log=False
    )
    assert not allowed, "Firefox logins should be denied"
    print("  [OK] Firefox logins blocked")

    print("  PASS")


def test_deny_list_system():
    """Test that system files are blocked."""
    print("\n[TEST] Deny list - system files")
    sm = SecurityManager(use_persistent_audit=False)

    # Windows System32
    allowed, reason = sm.is_allowed(
        "C:/Windows/System32/cmd.exe",
        Permission.EXECUTE,
        auto_log=False
    )
    assert not allowed, "System32 should be denied"
    print("  [OK] System32 blocked")

    print("  PASS")


def test_allow_list_indexed_paths():
    """Test that indexed paths are allowed."""
    print("\n[TEST] Allow list - indexed paths")
    sm = SecurityManager(use_persistent_audit=False)

    # Documents should be allowed
    allowed, reason = sm.is_allowed(
        "/path/to/your/project/Documents/test.txt",
        Permission.READ,
        auto_log=False
    )
    assert allowed, "Documents should be allowed"
    print("  [OK] Documents path allowed")

    # Project files should be allowed
    allowed, reason = sm.is_allowed(
        "/path/to/your/project/Proyectos/RAG/README.md",
        Permission.READ,
        auto_log=False
    )
    assert allowed, "Project files should be allowed"
    print("  [OK] Project path allowed")

    print("  PASS")


def test_permission_levels():
    """Test permission level restrictions."""
    print("\n[TEST] Permission levels")

    # SAFE level - only READ and SEARCH
    sm_safe = SecurityManager(permission_level=PermissionLevel.SAFE, use_persistent_audit=False)

    allowed, _ = sm_safe.is_allowed(
        "/path/to/your/project/Documents/test.txt",
        Permission.READ,
        auto_log=False
    )
    assert allowed, "SAFE should allow READ"
    print("  [OK] SAFE allows READ")

    allowed, reason = sm_safe.is_allowed(
        "/path/to/your/project/Documents/test.txt",
        Permission.WRITE,
        auto_log=False
    )
    assert not allowed, "SAFE should deny WRITE"
    print("  [OK] SAFE denies WRITE")

    # ELEVATED level - can WRITE
    sm_elevated = SecurityManager(permission_level=PermissionLevel.ELEVATED, use_persistent_audit=False)

    allowed, _ = sm_elevated.is_allowed(
        "/path/to/your/project/Documents/test.txt",
        Permission.WRITE,
        auto_log=False
    )
    assert allowed, "ELEVATED should allow WRITE"
    print("  [OK] ELEVATED allows WRITE")

    allowed, _ = sm_elevated.is_allowed(
        "/path/to/your/project/Documents/test.txt",
        Permission.DELETE,
        auto_log=False
    )
    assert not allowed, "ELEVATED should deny DELETE"
    print("  [OK] ELEVATED denies DELETE")

    # ADMIN level - can do everything (except denied paths)
    sm_admin = SecurityManager(permission_level=PermissionLevel.ADMIN, use_persistent_audit=False)

    allowed, _ = sm_admin.is_allowed(
        "/path/to/your/project/Documents/test.txt",
        Permission.DELETE,
        auto_log=False
    )
    assert allowed, "ADMIN should allow DELETE"
    print("  [OK] ADMIN allows DELETE")

    print("  PASS")


def test_audit_logger():
    """Test AuditLogger functionality."""
    print("\n[TEST] AuditLogger")

    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name

    try:
        audit = AuditLogger(db_path=db_path)

        # Log various events
        audit.log_allowed(
            event_type=EventType.FILE_ACCESS,
            path="C:/test.txt",
            operation="READ"
        )

        audit.log_denied(
            event_type=EventType.FILE_WRITE,
            path="C:/sensitive.txt",
            operation="WRITE",
            reason="Insufficient permissions"
        )

        # Get recent events
        events = audit.get_recent_events(limit=10)
        assert len(events) == 2, f"Expected 2 events, got {len(events)}"
        print("  [OK] Logged 2 events")

        # Check statistics
        stats = audit.get_stats()
        assert stats['total_events'] == 2
        assert stats['by_result']['ALLOWED'] == 1
        assert stats['by_result']['DENIED'] == 1
        print("  [OK] Statistics correct")

        print("  PASS")

    finally:
        Path(db_path).unlink()


def test_security_integration():
    """Test integration between SecurityManager and AuditLogger."""
    print("\n[TEST] Security Integration")

    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name

    try:
        sm = SecurityManager(use_persistent_audit=True)
        sm.audit_logger = AuditLogger(db_path=db_path)

        # Perform operations
        sm.is_allowed("/path/to/your/project/Documents/test.txt", Permission.READ)
        sm.is_allowed("/path/to/your/project/.ssh/id_rsa", Permission.READ)

        # Check that events were logged to database
        events = sm.audit_logger.get_recent_events()
        assert len(events) >= 2, f"Expected at least 2 events, got {len(events)}"
        print("  [OK] SecurityManager logs to AuditLogger")

        # Verify both allowed and denied are logged
        results = [e['result'] for e in events]
        assert 'ALLOWED' in results
        assert 'DENIED' in results
        print("  [OK] Both ALLOWED and DENIED events logged")

        print("  PASS")

    finally:
        Path(db_path).unlink()


def run_all_tests():
    """Run all security tests."""
    print("="*80)
    print("JARVIS SECURITY TESTS")
    print("="*80)

    tests = [
        test_deny_list_credentials,
        test_deny_list_browsers,
        test_deny_list_system,
        test_allow_list_indexed_paths,
        test_permission_levels,
        test_audit_logger,
        test_security_integration,
    ]

    passed = 0
    failed = 0

    for test in tests:
        try:
            test()
            passed += 1
        except AssertionError as e:
            failed += 1
            print(f"  FAIL: {e}")
        except Exception as e:
            failed += 1
            print(f"  ERROR: {e}")

    print("\n" + "="*80)
    print(f"RESULTS: {passed} passed, {failed} failed")
    print("="*80)

    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
