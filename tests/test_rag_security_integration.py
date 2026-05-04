"""
Test RAG Pipeline with Security Integration.

Tests that the SecurityManager is properly integrated with RAG pipeline
and blocks dangerous files while allowing safe ones.
"""
import sys
import tempfile
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))


import pytest

from jarvis.security import PermissionLevel, SecurityManager

try:
    from rag_pipeline import RAGPipeline
except ImportError as _e:
    pytest.skip(f"Legacy RAG pipeline deps not available: {_e}", allow_module_level=True)


def create_test_security_manager(permission_level=PermissionLevel.NORMAL):
    """Create SecurityManager that allows temp files for testing."""
    # Create a custom SecurityManager with temp files whitelisted
    sm = SecurityManager(
        permission_level=permission_level,
        use_persistent_audit=False  # Don't pollute audit DB during tests
    )

    # Override is_denied to allow temp files
    original_is_denied = sm.is_denied

    def custom_is_denied(path):
        # Allow temp files for testing
        if '/Temp/' in str(path) or '\\Temp\\' in str(path):
            return False, None
        return original_is_denied(path)

    sm.is_denied = custom_is_denied
    return sm


def test_ingest_allowed_files():
    """Test that allowed files are ingested successfully."""
    print("\n[TEST] Ingest allowed files")

    # Create temporary test files
    temp_dir = Path(tempfile.mkdtemp())

    try:
        # Create a safe document
        safe_doc = temp_dir / "safe_document.txt"
        safe_doc.write_text("This is a safe document that should be indexed.")

        # Create RAG pipeline with test security manager
        security_mgr = create_test_security_manager(PermissionLevel.NORMAL)
        pipeline = RAGPipeline(
            store_dir=str(temp_dir / "vectorstore"),
            cache_dir=str(temp_dir / "cache"),
            log_dir=str(temp_dir / "logs"),
            security_manager=security_mgr,
            debug=True
        )

        # Ingest the safe file
        result = pipeline.ingest([str(safe_doc)])

        # Verify it was ingested
        assert result['chunks'] > 0, "Safe document should be ingested"
        assert result['security_blocked'] == 0, "No files should be blocked"
        print(f"  [OK] Ingested {result['chunks']} chunks")
        print("  [OK] 0 files blocked by security")

        # Check stats
        stats = pipeline.stats()
        assert stats['total_chunks'] > 0
        print(f"  [OK] Vector store has {stats['total_chunks']} chunks")

        print("  PASS")

    finally:
        # Cleanup
        import shutil
        shutil.rmtree(temp_dir, ignore_errors=True)


def test_ingest_blocked_files():
    """Test that dangerous files are blocked by security."""
    print("\n[TEST] Ingest blocked files")

    # Create temporary test files
    temp_dir = Path(tempfile.mkdtemp())

    try:
        # Create a fake .env file (should be blocked)
        env_file = temp_dir / ".env"
        env_file.write_text("API_KEY=secret123\nPASSWORD=mysecret")

        # Create a fake SSH key (should be blocked)
        ssh_dir = temp_dir / ".ssh"
        ssh_dir.mkdir()
        ssh_key = ssh_dir / "id_rsa"
        ssh_key.write_text("-----BEGIN PRIVATE KEY-----\nfake key content")

        # Create SecurityManager that does NOT whitelist temp files
        # This is the real security manager behavior
        security_mgr = SecurityManager(
            permission_level=PermissionLevel.NORMAL,
            use_persistent_audit=False
        )

        pipeline = RAGPipeline(
            store_dir=str(temp_dir / "vectorstore"),
            cache_dir=str(temp_dir / "cache"),
            log_dir=str(temp_dir / "logs"),
            security_manager=security_mgr,
            debug=True
        )

        # Try to ingest dangerous files
        result = pipeline.ingest([str(env_file), str(ssh_key)])

        # Verify they were blocked
        assert result['chunks'] == 0, "Dangerous files should not be ingested"
        assert result['security_blocked'] == 2, "Both files should be blocked"
        print("  [OK] 0 chunks ingested (blocked)")
        print(f"  [OK] {result['security_blocked']} files blocked by security")

        # Verify specific reasons - should be blocked by credentials pattern, not temp
        blocked_files = result['security_blocked_files']
        assert len(blocked_files) == 2
        for path, reason in blocked_files:
            # Check that they were blocked for the RIGHT reason (credentials)
            assert 'credentials' in reason.lower(), "Should be blocked by credentials, not temp"
            print(f"  [OK] Blocked: {Path(path).name} - {reason}")

        print("  PASS")

    finally:
        # Cleanup
        import shutil
        shutil.rmtree(temp_dir, ignore_errors=True)


def test_mixed_ingest():
    """Test ingesting mix of allowed and blocked files."""
    print("\n[TEST] Mixed ingest (allowed + blocked)")

    temp_dir = Path(tempfile.mkdtemp())

    try:
        # Create safe files
        safe1 = temp_dir / "document1.txt"
        safe1.write_text("This is a safe document.")

        safe2 = temp_dir / "document2.md"
        safe2.write_text("# Safe Markdown\n\nThis is safe content.")

        # Create dangerous file
        env_file = temp_dir / ".env"
        env_file.write_text("SECRET=abc123")

        # Create RAG pipeline
        pipeline = RAGPipeline(
            store_dir=str(temp_dir / "vectorstore"),
            cache_dir=str(temp_dir / "cache"),
            log_dir=str(temp_dir / "logs"),
            permission_level=PermissionLevel.NORMAL,
            debug=True
        )

        # Ingest all files
        files = [str(safe1), str(safe2), str(env_file)]
        result = pipeline.ingest(files)

        # Verify results
        assert result['chunks'] > 0, "Safe files should be ingested"
        assert result['security_blocked'] == 1, "1 file should be blocked"
        print(f"  [OK] Ingested {result['chunks']} chunks from safe files")
        print(f"  [OK] Blocked {result['security_blocked']} dangerous file")

        # Verify the blocked file
        blocked = result['security_blocked_files']
        assert len(blocked) == 1
        assert '.env' in blocked[0][0]
        print(f"  [OK] Correctly blocked: {Path(blocked[0][0]).name}")

        print("  PASS")

    finally:
        # Cleanup
        import shutil
        shutil.rmtree(temp_dir, ignore_errors=True)


def test_security_stats():
    """Test getting security statistics from pipeline."""
    print("\n[TEST] Security statistics")

    temp_dir = Path(tempfile.mkdtemp())

    try:
        # Create test files
        safe_doc = temp_dir / "safe.txt"
        safe_doc.write_text("Safe content")

        dangerous_doc = temp_dir / ".env"
        dangerous_doc.write_text("SECRET=123")

        # Create pipeline
        pipeline = RAGPipeline(
            store_dir=str(temp_dir / "vectorstore"),
            cache_dir=str(temp_dir / "cache"),
            log_dir=str(temp_dir / "logs"),
            permission_level=PermissionLevel.NORMAL
        )

        # Ingest files
        pipeline.ingest([str(safe_doc), str(dangerous_doc)])

        # Get security stats
        sec_stats = pipeline.security_stats()

        assert sec_stats['total_operations'] >= 2
        assert sec_stats['allowed'] >= 1
        assert sec_stats['denied'] >= 1
        print(f"  [OK] Total operations: {sec_stats['total_operations']}")
        print(f"  [OK] Allowed: {sec_stats['allowed']}")
        print(f"  [OK] Denied: {sec_stats['denied']}")

        # Get audit log
        audit_log = pipeline.get_audit_log(limit=10)
        assert len(audit_log) > 0
        print(f"  [OK] Audit log has {len(audit_log)} entries")

        # Check combined stats
        stats = pipeline.stats()
        assert 'security' in stats
        assert stats['security']['total_operations'] >= 2
        print("  [OK] Combined stats include security metrics")

        print("  PASS")

    finally:
        # Cleanup
        import shutil
        shutil.rmtree(temp_dir, ignore_errors=True)


def test_permission_levels():
    """Test different permission levels."""
    print("\n[TEST] Permission levels")

    temp_dir = Path(tempfile.mkdtemp())

    try:
        # Create a document
        doc = temp_dir / "test.txt"
        doc.write_text("Test content")

        # Test with SAFE level (should allow READ)
        security_safe = create_test_security_manager(PermissionLevel.SAFE)
        pipeline_safe = RAGPipeline(
            store_dir=str(temp_dir / "vectorstore_safe"),
            cache_dir=str(temp_dir / "cache"),
            log_dir=str(temp_dir / "logs"),
            security_manager=security_safe
        )

        result = pipeline_safe.ingest([str(doc)])
        assert result['chunks'] > 0, "SAFE level should allow READ"
        print("  [OK] SAFE level allows ingestion")

        # Test with ADMIN level
        security_admin = create_test_security_manager(PermissionLevel.ADMIN)
        pipeline_admin = RAGPipeline(
            store_dir=str(temp_dir / "vectorstore_admin"),
            cache_dir=str(temp_dir / "cache"),
            log_dir=str(temp_dir / "logs"),
            security_manager=security_admin
        )

        result = pipeline_admin.ingest([str(doc)])
        assert result['chunks'] > 0, "ADMIN level should allow READ"
        print("  [OK] ADMIN level allows ingestion")

        print("  PASS")

    finally:
        # Cleanup
        import shutil
        shutil.rmtree(temp_dir, ignore_errors=True)


def run_all_tests():
    """Run all RAG security integration tests."""
    print("="*80)
    print("RAG SECURITY INTEGRATION TESTS")
    print("="*80)

    tests = [
        test_ingest_allowed_files,
        test_ingest_blocked_files,
        test_mixed_ingest,
        test_security_stats,
        test_permission_levels,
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
            import traceback
            traceback.print_exc()

    print("\n" + "="*80)
    print(f"RESULTS: {passed} passed, {failed} failed")
    print("="*80)

    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
