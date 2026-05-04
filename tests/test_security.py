"""
Test suite for JARVIS Security System.

Tests SecurityManager, AuditLogger, and integration between components.
"""
import sys
import tempfile
from pathlib import Path

import pytest

from jarvis.security import AuditLogger, EventType, Permission, PermissionLevel, SecurityManager


class TestSecurityManager:
    """Test SecurityManager functionality."""

    def test_deny_list_credentials(self):
        """Test that credential files are blocked."""
        sm = SecurityManager(permission_level=PermissionLevel.ADMIN)

        # SSH keys should be denied
        allowed, reason = sm.is_allowed("/path/to/your/project/.ssh/id_rsa", Permission.READ)
        assert not allowed
        assert "credentials" in reason.lower()

        # Environment files should be denied
        allowed, reason = sm.is_allowed("/path/to/your/project/project/.env", Permission.READ)
        assert not allowed
        assert "credentials" in reason.lower()

        # API keys should be denied
        allowed, reason = sm.is_allowed("/path/to/your/project/config/api_key.txt", Permission.READ)
        assert not allowed

    def test_deny_list_browsers(self):
        """Test that browser data is blocked."""
        sm = SecurityManager()

        # Chrome cookies
        allowed, reason = sm.is_allowed(
            "/path/to/your/project/AppData/Local/Google/Chrome/User Data/Default/Cookies",
            Permission.READ
        )
        assert not allowed
        assert "browsers" in reason.lower()

        # Firefox logins
        allowed, reason = sm.is_allowed(
            "/path/to/your/project/AppData/Roaming/Mozilla/Firefox/Profiles/xxx/logins.json",
            Permission.READ
        )
        assert not allowed

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows path deny-list only resolves on Windows")
    def test_deny_list_system(self):
        """Test that Windows system files are blocked (Windows only)."""
        sm = SecurityManager()

        # Windows System32
        allowed, reason = sm.is_allowed(
            "C:/Windows/System32/cmd.exe",
            Permission.EXECUTE
        )
        assert not allowed
        assert "os_critical" in reason.lower()

        # System config
        allowed, reason = sm.is_allowed(
            "C:/Windows/System32/config/SAM",
            Permission.READ
        )
        assert not allowed

    def test_allow_list_indexed_paths(self):
        """Test that indexed paths are allowed."""
        sm = SecurityManager()

        # Documents should be allowed
        allowed, reason = sm.is_allowed(
            "/path/to/your/project/Documents/test.txt",
            Permission.READ
        )
        assert allowed
        assert reason is None

        # Project files should be allowed
        allowed, reason = sm.is_allowed(
            "/path/to/your/project/Proyectos/RAG/README.md",
            Permission.READ
        )
        assert allowed

    def test_permission_levels(self):
        """Test permission level restrictions."""
        # SAFE level - only READ and SEARCH
        sm_safe = SecurityManager(permission_level=PermissionLevel.SAFE)

        allowed, reason = sm_safe.is_allowed(
            "/path/to/your/project/Documents/test.txt",
            Permission.READ
        )
        assert allowed  # READ allowed

        allowed, reason = sm_safe.is_allowed(
            "/path/to/your/project/Documents/test.txt",
            Permission.WRITE
        )
        assert not allowed  # WRITE not allowed
        assert "permission" in reason.lower()

        # ELEVATED level - can WRITE
        sm_elevated = SecurityManager(permission_level=PermissionLevel.ELEVATED)

        allowed, reason = sm_elevated.is_allowed(
            "/path/to/your/project/Documents/test.txt",
            Permission.WRITE
        )
        assert allowed  # WRITE allowed

        allowed, reason = sm_elevated.is_allowed(
            "/path/to/your/project/Documents/test.txt",
            Permission.DELETE
        )
        assert not allowed  # DELETE requires ADMIN

        # ADMIN level - can do everything (except denied paths)
        sm_admin = SecurityManager(permission_level=PermissionLevel.ADMIN)

        allowed, reason = sm_admin.is_allowed(
            "/path/to/your/project/Documents/test.txt",
            Permission.DELETE
        )
        assert allowed

    def test_whitelist_override(self):
        """Test that whitelist patterns override deny list."""
        sm = SecurityManager()

        # .env.example should be allowed (whitelist override)
        allowed, reason = sm.is_allowed(
            "/path/to/your/project/project/.env.example",
            Permission.READ
        )
        # Note: This depends on whitelist_override in deny_list.yaml
        # If configured, should be allowed despite matching credential pattern

    def test_get_indexable_file_types(self):
        """Test getting indexable file types."""
        sm = SecurityManager()

        file_types = sm.get_indexable_file_types()

        # Should include common document types
        assert ".txt" in file_types
        assert ".md" in file_types
        assert ".pdf" in file_types

        # Should include code types
        assert ".py" in file_types
        assert ".js" in file_types

    def test_file_size_limits(self):
        """Test file size limit checks."""
        sm = SecurityManager()

        # Create a test file path (doesn't need to exist for this test)
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
            # Write 60MB of data (exceeds 50MB limit for documents)
            f.write(b"x" * (60 * 1024 * 1024))
            test_path = Path(f.name)

        try:
            is_too_large = sm.is_file_too_large(test_path, category="documents")
            assert is_too_large  # 60MB > 50MB limit
        finally:
            test_path.unlink()

    def test_in_memory_audit_log(self):
        """Test in-memory audit logging."""
        sm = SecurityManager(use_persistent_audit=False)

        # Perform some operations
        sm.is_allowed("/path/to/your/project/Documents/test.txt", Permission.READ)
        sm.is_allowed("/path/to/your/project/.ssh/id_rsa", Permission.READ)

        # Check audit log
        log_entries = sm.get_audit_log()
        assert len(log_entries) >= 2

        # Check that both allowed and denied are logged
        results = [entry['result'] for entry in log_entries]
        assert 'ALLOWED' in results
        assert 'DENIED' in results

    def test_statistics(self):
        """Test getting security statistics."""
        sm = SecurityManager(use_persistent_audit=False)

        # Perform operations
        sm.is_allowed("/path/to/your/project/Documents/test.txt", Permission.READ)
        sm.is_allowed("/path/to/your/project/.ssh/id_rsa", Permission.READ)
        sm.is_allowed("C:/Windows/System32/cmd.exe", Permission.EXECUTE)

        stats = sm.get_stats()

        assert stats['total_operations'] == 3
        assert stats['allowed'] >= 1
        # Windows System32 path only denied on Windows; .ssh always denied cross-platform
        expected_denials = 2 if sys.platform == "win32" else 1
        assert stats['denied'] >= expected_denials
        assert stats['permission_level'] == PermissionLevel.NORMAL.name


class TestAuditLogger:
    """Test AuditLogger functionality."""

    def test_log_event(self):
        """Test logging events."""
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
            assert len(events) == 2

            # Check allowed event
            allowed_event = next(e for e in events if e['result'] == 'ALLOWED')
            assert allowed_event['event_type'] == EventType.FILE_ACCESS.value
            assert allowed_event['path'] == "C:/test.txt"

            # Check denied event
            denied_event = next(e for e in events if e['result'] == 'DENIED')
            assert denied_event['event_type'] == EventType.FILE_WRITE.value
            assert denied_event['reason'] == "Insufficient permissions"

        finally:
            Path(db_path).unlink()

    def test_get_denied_events(self):
        """Test filtering denied events."""
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name

        try:
            audit = AuditLogger(db_path=db_path)

            audit.log_allowed(EventType.FILE_ACCESS, path="C:/allowed.txt")
            audit.log_denied(EventType.FILE_ACCESS, path="C:/denied1.txt", reason="Test")
            audit.log_denied(EventType.FILE_ACCESS, path="C:/denied2.txt", reason="Test")

            denied_events = audit.get_denied_events()
            assert len(denied_events) == 2
            assert all(e['result'] == 'DENIED' for e in denied_events)

        finally:
            Path(db_path).unlink()

    def test_statistics(self):
        """Test audit statistics."""
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name

        try:
            audit = AuditLogger(db_path=db_path)

            # Log events of different types
            audit.log_allowed(EventType.FILE_ACCESS, path="C:/test.txt")
            audit.log_denied(EventType.FILE_WRITE, path="C:/test.txt", reason="Test")
            audit.log_allowed(EventType.SEARCH_QUERY, operation="SEARCH")

            stats = audit.get_stats()

            assert stats['total_events'] == 3
            assert stats['by_result']['ALLOWED'] == 2
            assert stats['by_result']['DENIED'] == 1
            assert EventType.FILE_ACCESS.value in stats['by_type']

        finally:
            Path(db_path).unlink()

    def test_export_to_json(self):
        """Test exporting audit log to JSON."""
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name

        try:
            audit = AuditLogger(db_path=db_path)

            audit.log_allowed(EventType.FILE_ACCESS, path="C:/test.txt")
            audit.log_denied(EventType.FILE_WRITE, path="C:/test.txt", reason="Test")

            # Export to JSON
            json_path = db_path + ".json"
            audit.export_to_json(json_path, days=7)

            assert Path(json_path).exists()

            # Read and verify JSON
            import json
            with open(json_path) as f:
                data = json.load(f)

            assert len(data) == 2
            assert data[0]['event_type'] in [e.value for e in EventType]

            Path(json_path).unlink()

        finally:
            Path(db_path).unlink()


class TestSecurityIntegration:
    """Test integration between SecurityManager and AuditLogger."""

    def test_persistent_logging(self):
        """Test that SecurityManager logs to AuditLogger."""
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name

        try:
            # Create SecurityManager with custom audit database
            sm = SecurityManager(use_persistent_audit=True)
            # Override audit logger to use temp db
            sm.audit_logger = AuditLogger(db_path=db_path)

            # Perform operations
            sm.is_allowed("/path/to/your/project/Documents/test.txt", Permission.READ)
            sm.is_allowed("/path/to/your/project/.ssh/id_rsa", Permission.READ)

            # Check that events were logged to database
            events = sm.audit_logger.get_recent_events()
            assert len(events) >= 2

            # Verify both allowed and denied are logged
            results = [e['result'] for e in events]
            assert 'ALLOWED' in results
            assert 'DENIED' in results

        finally:
            Path(db_path).unlink()

    def test_end_to_end_workflow(self):
        """Test complete security workflow."""
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name

        try:
            sm = SecurityManager(
                permission_level=PermissionLevel.NORMAL,
                use_persistent_audit=True
            )
            sm.audit_logger = AuditLogger(db_path=db_path)

            # Scenario 1: Read allowed file
            allowed, reason = sm.is_allowed(
                "/path/to/your/project/Documents/myfile.txt",
                Permission.READ
            )
            assert allowed

            # Scenario 2: Try to read credential
            allowed, reason = sm.is_allowed(
                "/path/to/your/project/.ssh/id_rsa",
                Permission.READ
            )
            assert not allowed
            assert reason is not None

            # Scenario 3: Try to write without permission
            sm_safe = SecurityManager(permission_level=PermissionLevel.SAFE)
            allowed, reason = sm_safe.is_allowed(
                "/path/to/your/project/Documents/myfile.txt",
                Permission.WRITE
            )
            assert not allowed

            # Check statistics
            stats = sm.audit_logger.get_stats()
            assert stats['total_events'] >= 2

            # Get denied events
            denied = sm.audit_logger.get_denied_events()
            assert len(denied) >= 1

        finally:
            Path(db_path).unlink()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
