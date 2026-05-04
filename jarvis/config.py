"""Jarvis Configuration."""
import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class JarvisConfig:
    """Configuration for Jarvis system."""

    # Voice Input (STT)
    stt_model: str = "small"  # Whisper model: tiny, base, small, medium, large (small = mejor precisión)
    stt_language: str = "es"  # Spanish by default
    stt_device: str = "cpu"  # or "cuda"

    # Wake Word
    wake_word_enabled: bool = True
    wake_word: str = "jarvis"
    wake_word_threshold: float = 0.5

    # Voice Output (TTS)
    tts_enabled: bool = True
    tts_engine: str = "pyttsx3"  # pyttsx3 (offline) or elevenlabs (online)
    tts_voice: str = "spanish"
    tts_rate: int = 150  # words per minute

    # LLM & RAG
    llm_provider: str = "ollama"  # ollama, openai, anthropic
    llm_model: str = "llama3.2:3b"
    rag_enabled: bool = True
    rag_top_k: int = 3
    rag_context_budget: int = 1500

    # Actions & Security
    actions_enabled: bool = True
    allowed_commands: list[str] = field(default_factory=lambda: [
        "dir", "ls", "pwd", "cd", "cat", "type",
        "whoami", "hostname", "ipconfig", "ifconfig",
        "netstat", "ps", "tasklist", "systeminfo"
    ])
    dangerous_commands: list[str] = field(default_factory=lambda: [
        "rm -rf", "del /f", "format", "shutdown", "reboot",
        "dd", "mkfs", ":(){:|:&};:"  # fork bomb
    ])
    require_confirmation: list[str] = field(default_factory=lambda: [
        "shutdown", "reboot", "rm", "del", "kill", "pkill"
    ])

    # Memory
    conversation_buffer_size: int = 10  # last N messages
    long_term_memory_enabled: bool = True

    # NLU (Natural Language Understanding)
    use_rasa_nlu: bool = False  # Enable Rasa NLU (requires: pip install rasa)
    rasa_confidence_threshold: float = 0.6  # Minimum confidence for Rasa (0-1)

    # Logging
    log_level: str = "WARNING"  # Changed from INFO to WARNING for better performance
    log_file: Path = Path("logs/jarvis.log")
    log_actions: bool = True

    # Paths
    base_dir: Path = Path(os.getcwd())
    data_dir: Path = Path("data")
    vectorstore_dir: Path = Path("vectorstore")
    cache_dir: Path = Path("cache")

    # API Keys (from environment)
    openai_api_key: str = field(default_factory=lambda: os.getenv("OPENAI_API_KEY", ""))
    anthropic_api_key: str = field(default_factory=lambda: os.getenv("ANTHROPIC_API_KEY", ""))
    elevenlabs_api_key: str = field(default_factory=lambda: os.getenv("ELEVENLABS_API_KEY", ""))

    def __post_init__(self):
        """Ensure directories exist."""
        self.log_file.parent.mkdir(parents=True, exist_ok=True)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
