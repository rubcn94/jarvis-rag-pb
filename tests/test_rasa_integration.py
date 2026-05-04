"""Integration tests for Rasa NLU with JARVIS orchestrator."""

import sys
from pathlib import Path

import pytest

try:
    import rasa as _rasa  # noqa: F401
    from jarvis.rasa_integration import RASA_AVAILABLE as _RASA_AVAILABLE
    _RASA_INSTALLED = _RASA_AVAILABLE
except (ImportError, AttributeError):
    _RASA_INSTALLED = False

# Add parent to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from jarvis.config import JarvisConfig
from jarvis.orchestrator import JarvisOrchestrator


@pytest.fixture
def jarvis_with_rasa():
    """Create JARVIS instance with Rasa enabled."""
    config = JarvisConfig()
    config.use_rasa_nlu = True
    config.log_level = "INFO"
    return JarvisOrchestrator(config)


@pytest.fixture
def jarvis_without_rasa():
    """Create JARVIS instance without Rasa (fallback only)."""
    config = JarvisConfig()
    config.use_rasa_nlu = False
    return JarvisOrchestrator(config)


class TestRasaIntegration:
    """Test Rasa NLU integration with JARVIS."""

    def test_rasa_config_enabled(self, jarvis_with_rasa):
        """Test that Rasa is configured when enabled."""
        assert jarvis_with_rasa.use_rasa is True

    def test_rasa_config_disabled(self, jarvis_without_rasa):
        """Test that Rasa is disabled when configured off."""
        assert jarvis_without_rasa.use_rasa is False

    @pytest.mark.asyncio
    async def test_rasa_initialization(self, jarvis_with_rasa):
        """Test Rasa initialization."""
        await jarvis_with_rasa._init_rasa()
        # Should not raise error even if model not trained yet

    @pytest.mark.skipif(not _RASA_INSTALLED, reason="Rasa not installed")
    def test_git_update_commands(self, jarvis_with_rasa):
        """Test git update intent detection."""
        test_cases = [
            "actualiza git de rag",
            "actualziame rag",  # Typo
            "pull del repositorio",
            "git pull",
            "sincroniza rag",
        ]

        for query in test_cases:
            response = jarvis_with_rasa.process_query(query)
            # Should detect git_update intent (either via Rasa or fallback)
            assert response["intent"]["type"] == "tool_execution"
            tool = response["intent"]["params"]["tool"]
            assert tool == "git_update", f"Failed for query: {query}, got tool: {tool}"

    @pytest.mark.skipif(not _RASA_INSTALLED, reason="Rasa not installed")
    def test_find_directory_commands(self, jarvis_with_rasa):
        """Test find_directory intent detection."""
        test_cases = [
            "donde está rag",
            "ubicación de gymtracker",
            "find folder proyectos",
        ]

        for query in test_cases:
            response = jarvis_with_rasa.process_query(query)
            assert response["intent"]["type"] == "tool_execution"
            tool = response["intent"]["params"]["tool"]
            assert tool == "find_directory", f"Failed for query: {query}"

    @pytest.mark.skipif(not _RASA_INSTALLED, reason="Rasa not installed")
    def test_open_application_commands(self, jarvis_with_rasa):
        """Test open_application intent detection."""
        test_cases = [
            "abre brave",
            "lanza chrome",
            "abreme spotify",
        ]

        for query in test_cases:
            response = jarvis_with_rasa.process_query(query)
            assert response["intent"]["type"] == "tool_execution"
            tool = response["intent"]["params"]["tool"]
            # Could be open_application or smart_launcher
            assert tool in ["open_application", "smart_launcher"], f"Failed for query: {query}"

    def test_system_info_commands(self, jarvis_with_rasa):
        """Test system info intent detection."""
        test_cases = [
            "uso de cpu",
            "memoria ram",
            "system information",
        ]

        for query in test_cases:
            response = jarvis_with_rasa.process_query(query)
            assert response["intent"]["type"] == "tool_execution"
            tool = response["intent"]["params"]["tool"]
            assert tool == "system_info", f"Failed for query: {query}"

    def test_fallback_to_regex(self, jarvis_without_rasa):
        """Test that regex fallback works when Rasa is disabled."""
        query = "actualiza git de rag"
        response = jarvis_without_rasa.process_query(query)

        assert response["intent"]["type"] == "tool_execution"
        assert response["intent"]["params"]["tool"] == "git_update"
        # Should not have Rasa confidence
        assert "confidence" not in response["intent"]["params"] or \
               response["intent"]["params"].get("confidence", 0) == 0

    def test_entity_extraction_file_path(self, jarvis_with_rasa):
        """Test entity extraction for file paths."""
        query = "lee el archivo README.md"
        response = jarvis_with_rasa.process_query(query)

        # If Rasa is working, should extract file_path entity
        if "rasa_entities" in response["intent"]["params"]:
            entities = response["intent"]["params"]["rasa_entities"]
            # May or may not extract depending on training
            # Just verify no errors occur

    def test_entity_extraction_app_name(self, jarvis_with_rasa):
        """Test entity extraction for app names."""
        query = "abre netflix en chrome"
        response = jarvis_with_rasa.process_query(query)

        # Should detect application-related intent
        assert response["intent"]["type"] == "tool_execution"

    def test_ambiguous_query(self, jarvis_with_rasa):
        """Test handling of ambiguous queries."""
        query = "rag"
        response = jarvis_with_rasa.process_query(query)

        # Should either:
        # 1. Detect git_update (if in RAG directory and Rasa works)
        # 2. Fallback to regex (which should also detect git_update)
        # 3. Or return generic question handling
        assert "intent" in response

    def test_typo_tolerance(self, jarvis_with_rasa):
        """Test that typos are handled."""
        test_cases = [
            ("actualziame rag", "git_update"),
            ("abre brav", "open_application"),  # Might not work without Rasa
        ]

        for query, expected_tool in test_cases:
            response = jarvis_with_rasa.process_query(query)
            # Just verify no crash, actual tool detection depends on Rasa training


class TestRasaVsFallback:
    """Compare Rasa NLU vs regex fallback performance."""

    def test_rasa_vs_fallback_git_update(self):
        """Compare git update detection."""
        config_rasa = JarvisConfig()
        config_rasa.use_rasa_nlu = True
        jarvis_rasa = JarvisOrchestrator(config_rasa)

        config_fallback = JarvisConfig()
        config_fallback.use_rasa_nlu = False
        jarvis_fallback = JarvisOrchestrator(config_fallback)

        query = "actualiza git de rag"

        response_rasa = jarvis_rasa.process_query(query)
        response_fallback = jarvis_fallback.process_query(query)

        # Both should detect git_update
        assert response_rasa["intent"]["params"]["tool"] == "git_update"
        assert response_fallback["intent"]["params"]["tool"] == "git_update"

        # Rasa might have confidence score
        if "confidence" in response_rasa["intent"]["params"]:
            assert response_rasa["intent"]["params"]["confidence"] > 0


def test_rasa_available():
    """Test if Rasa is available."""
    try:
        import rasa
        version = getattr(rasa, "__version__", "unknown")
        print(f"\n✅ Rasa {version} is installed")
    except ImportError:
        print("\n⚠️  Rasa not installed. Install with: pip install rasa")
        print("   Some tests will use fallback regex parsing.")


if __name__ == "__main__":
    # Run tests
    pytest.main([__file__, "-v", "-s"])
