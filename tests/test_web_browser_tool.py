"""Tests for WebBrowserTool."""

import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest

try:
    from jarvis.tools.builtin.web_browser_tool import WebBrowserTool
except ImportError as _e:
    pytest.skip(f"WebBrowserTool deps not available: {_e}", allow_module_level=True)


def test_search_web():
    """Test web search functionality."""
    print("\n=== Testing Web Search ===")

    tool = WebBrowserTool()

    # Test Google search
    result = tool.execute(
        operation="search",
        query="python programming",
        engine="google"
    )

    print(f"Success: {result.success}")
    if result.data:
        print(f"Message: {result.data.get('message')}")
        print(f"Search URL: {result.data.get('url')}")
        print(f"Engine: {result.data.get('engine')}")

    assert result.success, "Search should succeed"
    assert "python" in result.data['url'].lower(), "URL should contain query"

    print("[PASS] Web search test")
    return True


def test_navigate_url():
    """Test URL navigation."""
    print("\n=== Testing URL Navigation ===")

    tool = WebBrowserTool()

    # Test navigation
    result = tool.execute(
        operation="navigate",
        url="https://www.example.com"
    )

    print(f"Success: {result.success}")
    if result.data:
        print(f"Message: {result.data.get('message')}")
        print(f"URL: {result.data.get('url')}")

    assert result.success, "Navigation should succeed"
    assert result.data['url'] == "https://www.example.com"

    print("[PASS] URL navigation test")
    return True


def test_fetch_content():
    """Test content fetching."""
    print("\n=== Testing Content Fetch ===")

    tool = WebBrowserTool()

    # Test fetching content from example.com
    result = tool.execute(
        operation="fetch",
        url="https://www.example.com",
        extract_text=True,
        max_length=1000
    )

    print(f"Success: {result.success}")
    if result.data:
        print(f"Message: {result.data.get('message')}")
        print(f"Status Code: {result.data.get('status_code')}")
        print(f"Content Type: {result.data.get('content_type')}")
        print(f"Title: {result.data.get('title')}")
        print(f"Text Length: {result.data.get('text_length')}")
        print(f"Text Preview: {result.data.get('text', '')[:100]}...")

    assert result.success, "Fetch should succeed"
    assert result.data['status_code'] == 200
    assert 'text' in result.data
    assert result.data['title'] is not None

    print("[PASS] Content fetch test")
    return True


def test_search_engines():
    """Test different search engines."""
    print("\n=== Testing Search Engines ===")

    tool = WebBrowserTool()
    engines = ["google", "duckduckgo", "bing", "ecosia"]

    for engine in engines:
        result = tool.execute(
            operation="search",
            query="test",
            engine=engine
        )

        print(f"{engine}: {'OK' if result.success else 'FAIL'}")
        assert result.success, f"{engine} search should succeed"
        assert engine in result.data['url'].lower() or 'google' in result.data['url'].lower()

    print("[PASS] All search engines test")
    return True


def test_invalid_operations():
    """Test error handling."""
    print("\n=== Testing Error Handling ===")

    tool = WebBrowserTool()

    # Test invalid operation
    result = tool.execute(operation="invalid")
    assert not result.success, "Invalid operation should fail"
    print("[OK] Invalid operation handled")

    # Test search without query
    result = tool.execute(operation="search")
    assert not result.success, "Search without query should fail"
    print("[OK] Missing query handled")

    # Test navigate without URL
    result = tool.execute(operation="navigate")
    assert not result.success, "Navigate without URL should fail"
    print("[OK] Missing URL handled")

    # Test fetch without URL
    result = tool.execute(operation="fetch")
    assert not result.success, "Fetch without URL should fail"
    print("[OK] Missing fetch URL handled")

    print("[PASS] Error handling test")
    return True


def main():
    """Run all tests."""
    print("=" * 60)
    print("WEB BROWSER TOOL TEST SUITE")
    print("=" * 60)

    tests = [
        ("Search Web", test_search_web),
        ("Navigate URL", test_navigate_url),
        ("Fetch Content", test_fetch_content),
        ("Search Engines", test_search_engines),
        ("Error Handling", test_invalid_operations),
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
        return 0
    else:
        print("\n[FAIL] Some tests failed")
        return 1


if __name__ == '__main__':
    exit_code = main()
    sys.exit(exit_code)
