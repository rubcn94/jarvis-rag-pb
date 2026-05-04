"""Tests for EmailTool.

NOTE: These are unit tests that test the tool structure.
Integration tests with real SMTP/IMAP servers require credentials.
"""

import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from jarvis.tools.builtin.email_tool import EmailTool


def test_tool_structure():
    """Test tool is properly structured."""
    print("\n=== Testing Tool Structure ===")

    tool = EmailTool()

    # Test properties
    assert tool.name == "email"
    assert tool.description is not None
    assert tool.category == "communication"
    print("[OK] Tool properties correct")

    # Test parameters
    params = tool.parameters()
    assert len(params) > 0
    print(f"[OK] Tool has {len(params)} parameters")

    # Check required parameter
    param_names = [p.name for p in params]
    assert "operation" in param_names
    assert "smtp_server" in param_names
    assert "imap_server" in param_names
    print("[OK] Required parameters present")

    print("[PASS] Tool structure test")
    return True


def test_missing_parameters():
    """Test error handling for missing parameters."""
    print("\n=== Testing Missing Parameters ===")

    tool = EmailTool()

    # Test send without required params
    result = tool.execute(operation="send")
    assert not result.success
    assert "Missing required parameters" in result.error
    print("[OK] Send missing params handled")

    # Test read without required params
    result = tool.execute(operation="read")
    assert not result.success
    assert "Missing required parameters" in result.error
    print("[OK] Read missing params handled")

    # Test list without required params
    result = tool.execute(operation="list")
    assert not result.success
    assert "Missing required parameters" in result.error
    print("[OK] List missing params handled")

    print("[PASS] Missing parameters test")
    return True


def test_invalid_operation():
    """Test invalid operation handling."""
    print("\n=== Testing Invalid Operation ===")

    tool = EmailTool()

    result = tool.execute(operation="invalid_op")
    assert not result.success
    assert "Unknown operation" in result.error
    print("[OK] Invalid operation handled")

    print("[PASS] Invalid operation test")
    return True


def test_parameter_types():
    """Test parameter type definitions."""
    print("\n=== Testing Parameter Types ===")

    tool = EmailTool()
    params = tool.parameters()

    # Check specific parameters
    operation_param = next(p for p in params if p.name == "operation")
    assert operation_param.required
    assert "send" in operation_param.description
    print("[OK] Operation parameter correct")

    smtp_port_param = next(p for p in params if p.name == "smtp_port")
    assert smtp_port_param.default == 587
    print("[OK] SMTP port default correct")

    imap_port_param = next(p for p in params if p.name == "imap_port")
    assert imap_port_param.default == 993
    print("[OK] IMAP port default correct")

    folder_param = next(p for p in params if p.name == "folder")
    assert folder_param.default == "INBOX"
    print("[OK] Folder default correct")

    print("[PASS] Parameter types test")
    return True


def main():
    """Run all tests."""
    print("=" * 60)
    print("EMAIL TOOL TEST SUITE (Unit Tests)")
    print("=" * 60)

    tests = [
        ("Tool Structure", test_tool_structure),
        ("Missing Parameters", test_missing_parameters),
        ("Invalid Operation", test_invalid_operation),
        ("Parameter Types", test_parameter_types),
    ]

    results = []
    for test_name, test_func in tests:
        try:
            passed = test_func()
            results.append((test_name, passed))
        except Exception as e:
            print(f"\n[ERROR] Test '{test_name}' crashed: {e}")
            import traceback
            traceback.print_exc()
            results.append((test_name, False))

    # Print summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)

    passed_count = sum(1 for _, passed in results if passed)
    total_count = len(results)

    for test_name, passed in results:
        status = "[PASS]" if passed else "[FAIL]"
        print(f"{status} {test_name}")

    print(f"\nTotal: {passed_count}/{total_count} tests passed")

    if passed_count == total_count:
        print("\n[SUCCESS] All tests passed!")
        print("\nNOTE: Integration tests with real SMTP/IMAP require credentials.")
        print("To test with real email, configure SMTP/IMAP settings and run:")
        print("  python -c 'from jarvis.tools.builtin import EmailTool; tool = EmailTool(); ...'")
        return 0
    else:
        print("\n[FAIL] Some tests failed")
        return 1


if __name__ == '__main__':
    exit_code = main()
    sys.exit(exit_code)
