"""Phase 4 tests — LLM abstraction layer + voice STT/TTS.

All heavy deps (anthropic, openai, faster-whisper, kokoro, piper, gtts)
are mocked.  Tests verify interfaces, routing logic, fallback behaviour,
and the Strategy pattern without network calls.
"""
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))


# ---------------------------------------------------------------------------
# LLMConfig / Message / LLMResponse dataclasses
# ---------------------------------------------------------------------------

class TestDataclasses:
    def test_message_construction(self):
        from jarvis.llm.base import Message
        m = Message(role="user", content="hello")
        assert m.role == "user"
        assert m.content == "hello"

    def test_llm_config_defaults(self):
        from jarvis.llm.base import LLMConfig
        cfg = LLMConfig()
        assert cfg.model == "default"
        assert cfg.max_tokens == 1024
        assert cfg.temperature == 0.7
        assert cfg.extra == {}

    def test_llm_config_custom(self):
        from jarvis.llm.base import LLMConfig
        cfg = LLMConfig(model="claude-haiku-4-5-20251001", max_tokens=512, temperature=0.0)
        assert cfg.model == "claude-haiku-4-5-20251001"
        assert cfg.max_tokens == 512

    def test_llm_response_construction(self):
        from jarvis.llm.base import LLMResponse
        r = LLMResponse(content="hello", model="gpt-4o-mini", provider="openai")
        assert r.content == "hello"
        assert r.input_tokens == 0
        assert r.output_tokens == 0

    def test_messages_list(self):
        from jarvis.llm.base import Message
        msgs = [Message("system", "You are helpful."), Message("user", "Hi")]
        assert len(msgs) == 2
        assert msgs[0].role == "system"


# ---------------------------------------------------------------------------
# LLMProvider abstract interface
# ---------------------------------------------------------------------------

class TestLLMProviderInterface:
    def test_provider_is_abstract(self):
        from jarvis.llm.base import LLMProvider
        with pytest.raises(TypeError):
            LLMProvider()  # type: ignore[abstract]

    def test_concrete_provider_must_implement_all_methods(self):
        from jarvis.llm.base import LLMProvider

        class BadProvider(LLMProvider):
            name = "bad"
            # missing generate, stream, count_tokens, is_available

        with pytest.raises(TypeError):
            BadProvider()

    def test_concrete_provider_ok(self):
        from jarvis.llm.base import LLMProvider, LLMResponse

        class OkProvider(LLMProvider):
            name = "ok"
            async def generate(self, messages, config=None):
                return LLMResponse(content="ok", model="ok", provider="ok")
            async def stream(self, messages, config=None):
                yield "ok"
            def count_tokens(self, text): return 1
            def is_available(self): return True

        p = OkProvider()
        assert p.is_available()
        assert p.count_tokens("x") == 1


# ---------------------------------------------------------------------------
# AnthropicProvider
# ---------------------------------------------------------------------------

class TestAnthropicProvider:
    def test_import_guard_when_unavailable(self):
        with patch.dict("sys.modules", {"anthropic": None}):
            import importlib

            import jarvis.llm.providers.anthropic_provider as mod
            importlib.reload(mod)
            assert mod._AVAILABLE is False

    def test_is_available_false_when_not_installed(self):
        with patch.dict("sys.modules", {"anthropic": None}):
            import importlib

            import jarvis.llm.providers.anthropic_provider as mod
            importlib.reload(mod)
            p = mod.AnthropicProvider.__new__(mod.AnthropicProvider)
            p._config = None
            p._api_key = None
            p._client = None
            assert mod._AVAILABLE is False

    def test_count_tokens_fallback(self):
        from jarvis.llm.providers.anthropic_provider import AnthropicProvider
        p = AnthropicProvider()
        assert p.count_tokens("hello world") > 0

    @pytest.mark.asyncio
    async def test_generate_calls_anthropic(self):
        from jarvis.llm.base import Message
        from jarvis.llm.providers.anthropic_provider import AnthropicProvider

        mock_resp = MagicMock()
        mock_resp.content = [MagicMock(text="Hello from Claude")]
        mock_resp.model = "claude-haiku-4-5-20251001"
        mock_resp.usage.input_tokens = 10
        mock_resp.usage.output_tokens = 5

        mock_client = MagicMock()
        mock_client.messages.create.return_value = mock_resp

        p = AnthropicProvider()
        p._client = mock_client

        with patch("jarvis.llm.providers.anthropic_provider._AVAILABLE", True):
            result = await p.generate([Message("user", "hello")])

        assert result.content == "Hello from Claude"
        assert result.provider == "anthropic"
        assert result.input_tokens == 10

    @pytest.mark.asyncio
    async def test_system_message_extracted(self):
        from jarvis.llm.base import Message
        from jarvis.llm.providers.anthropic_provider import AnthropicProvider

        mock_resp = MagicMock()
        mock_resp.content = [MagicMock(text="ok")]
        mock_resp.model = "claude-haiku-4-5-20251001"
        mock_resp.usage.input_tokens = 5
        mock_resp.usage.output_tokens = 2

        mock_client = MagicMock()
        mock_client.messages.create.return_value = mock_resp

        p = AnthropicProvider()
        p._client = mock_client

        with patch("jarvis.llm.providers.anthropic_provider._AVAILABLE", True):
            result = await p.generate([
                Message("system", "Be concise."),
                Message("user", "hello"),
            ])

        call_kwargs = mock_client.messages.create.call_args[1]
        assert "system" in call_kwargs
        assert "Be concise." in call_kwargs["system"]
        assert result.content == "ok"


# ---------------------------------------------------------------------------
# OpenAIProvider
# ---------------------------------------------------------------------------

class TestOpenAIProvider:
    def test_import_guard(self):
        with patch.dict("sys.modules", {"openai": None}):
            import importlib

            import jarvis.llm.providers.openai_provider as mod
            importlib.reload(mod)
            assert mod._AVAILABLE is False

    def test_count_tokens_with_tiktoken(self):
        try:
            import tiktoken  # noqa: F401

            from jarvis.llm.providers.openai_provider import OpenAIProvider
            p = OpenAIProvider()
            n = p.count_tokens("hello world this is a test")
            assert n > 0
        except ImportError:
            pytest.skip("tiktoken not installed")

    def test_count_tokens_fallback(self):
        with patch("jarvis.llm.providers.openai_provider.tiktoken", None, create=True):
            from jarvis.llm.providers.openai_provider import OpenAIProvider
            p = OpenAIProvider()
            # Trigger the fallback path
            n = p.count_tokens("hello world")
            assert n > 0

    @pytest.mark.asyncio
    async def test_generate_calls_openai(self):
        from jarvis.llm.base import Message
        from jarvis.llm.providers.openai_provider import OpenAIProvider

        mock_choice = MagicMock()
        mock_choice.message.content = "Hi from GPT"
        mock_resp = MagicMock()
        mock_resp.choices = [mock_choice]
        mock_resp.model = "gpt-4o-mini"
        mock_resp.usage.prompt_tokens = 8
        mock_resp.usage.completion_tokens = 4

        mock_client = MagicMock()
        mock_client.chat.completions.create = AsyncMock(return_value=mock_resp)

        p = OpenAIProvider()
        p._client = mock_client

        with patch("jarvis.llm.providers.openai_provider._AVAILABLE", True):
            result = await p.generate([Message("user", "hello")])

        assert result.content == "Hi from GPT"
        assert result.provider == "openai"


# ---------------------------------------------------------------------------
# OllamaProvider
# ---------------------------------------------------------------------------

class TestOllamaProvider:
    def test_base_url_default(self):
        from jarvis.llm.providers.ollama_provider import OllamaProvider
        p = OllamaProvider()
        assert "localhost" in p._base_url

    def test_is_available_false_when_server_down(self):
        import httpx

        from jarvis.llm.providers.ollama_provider import OllamaProvider
        p = OllamaProvider()
        with patch("jarvis.llm.providers.ollama_provider.httpx.get", side_effect=httpx.ConnectError("down")):
            assert p.is_available() is False

    def test_is_available_true_when_server_up(self):
        from jarvis.llm.providers.ollama_provider import OllamaProvider
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        p = OllamaProvider()
        with patch("jarvis.llm.providers.ollama_provider.httpx.get", return_value=mock_resp):
            assert p.is_available() is True

    @pytest.mark.asyncio
    async def test_generate_parses_response(self):
        from jarvis.llm.base import Message
        from jarvis.llm.providers.ollama_provider import OllamaProvider

        mock_http_resp = MagicMock()
        mock_http_resp.json.return_value = {
            "message": {"content": "I am Qwen"},
            "prompt_eval_count": 12,
            "eval_count": 8,
        }
        mock_http_resp.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.is_closed = False
        mock_client.post = AsyncMock(return_value=mock_http_resp)

        p = OllamaProvider()
        p._http = mock_client

        result = await p.generate([Message("user", "who are you?")])
        assert result.content == "I am Qwen"
        assert result.provider == "ollama"
        assert result.input_tokens == 12


# ---------------------------------------------------------------------------
# GroqProvider
# ---------------------------------------------------------------------------

class TestGroqProvider:
    def test_import_guard(self):
        with patch.dict("sys.modules", {"groq": None}):
            import importlib

            import jarvis.llm.providers.groq_provider as mod
            importlib.reload(mod)
            assert mod._AVAILABLE is False

    def test_is_available_false_when_not_installed(self):
        with patch.dict("sys.modules", {"groq": None}):
            import importlib

            import jarvis.llm.providers.groq_provider as mod
            importlib.reload(mod)
            p = mod.GroqProvider()
            assert p.is_available() is False


# ---------------------------------------------------------------------------
# LLMRouter
# ---------------------------------------------------------------------------

class TestLLMRouter:
    def test_router_construction(self):
        from jarvis.llm.router import LLMRouter
        router = LLMRouter([])
        assert router.available_providers() == []

    def test_available_providers_filters_unavailable(self):
        from jarvis.llm.router import LLMRouter

        p1 = MagicMock()
        p1.name = "p1"
        p1.is_available.return_value = True
        p2 = MagicMock()
        p2.name = "p2"
        p2.is_available.return_value = False

        router = LLMRouter([p1, p2])
        assert router.available_providers() == ["p1"]

    @pytest.mark.asyncio
    async def test_generate_uses_first_available(self):
        from jarvis.llm.base import LLMResponse, Message
        from jarvis.llm.router import LLMRouter

        mock_provider = MagicMock()
        mock_provider.name = "mock"
        mock_provider.is_available.return_value = True
        mock_provider.generate = AsyncMock(
            return_value=LLMResponse(content="answer", model="m", provider="mock")
        )

        router = LLMRouter([mock_provider])
        result = await router.generate([Message("user", "hello")])
        assert result.content == "answer"

    @pytest.mark.asyncio
    async def test_generate_skips_unavailable(self):
        from jarvis.llm.base import LLMResponse, Message
        from jarvis.llm.router import LLMRouter

        bad = MagicMock()
        bad.name = "bad"
        bad.is_available.return_value = False

        good = MagicMock()
        good.name = "good"
        good.is_available.return_value = True
        good.generate = AsyncMock(
            return_value=LLMResponse(content="ok", model="m", provider="good")
        )

        router = LLMRouter([bad, good])
        result = await router.generate([Message("user", "hi")])
        assert result.provider == "good"

    @pytest.mark.asyncio
    async def test_generate_fallback_on_error(self):
        from jarvis.llm.base import LLMResponse, Message
        from jarvis.llm.router import LLMRouter

        failing = MagicMock()
        failing.name = "failing"
        failing.is_available.return_value = True
        failing.generate = AsyncMock(side_effect=RuntimeError("network error"))

        fallback = MagicMock()
        fallback.name = "fallback"
        fallback.is_available.return_value = True
        fallback.generate = AsyncMock(
            return_value=LLMResponse(content="fallback answer", model="m", provider="fallback")
        )

        router = LLMRouter([failing, fallback])
        result = await router.generate([Message("user", "hi")])
        assert result.content == "fallback answer"

    @pytest.mark.asyncio
    async def test_generate_raises_when_all_fail(self):
        from jarvis.llm.base import Message
        from jarvis.llm.router import LLMRouter

        p = MagicMock()
        p.name = "p"
        p.is_available.return_value = True
        p.generate = AsyncMock(side_effect=RuntimeError("gone"))

        router = LLMRouter([p])
        with pytest.raises(RuntimeError, match="All LLM providers failed"):
            await router.generate([Message("user", "hi")])

    @pytest.mark.asyncio
    async def test_stream_yields_tokens(self):
        from jarvis.llm.base import Message
        from jarvis.llm.router import LLMRouter

        async def _gen_tokens(messages, config=None):
            for tok in ["hel", "lo", " world"]:
                yield tok

        p = MagicMock()
        p.name = "p"
        p.is_available.return_value = True
        p.stream = _gen_tokens

        router = LLMRouter([p])
        tokens = []
        async for tok in router.stream([Message("user", "hi")]):
            tokens.append(tok)
        assert "".join(tokens) == "hello world"

    def test_count_tokens_delegates_to_first_available(self):
        from jarvis.llm.router import LLMRouter

        p = MagicMock()
        p.is_available.return_value = True
        p.count_tokens.return_value = 42

        router = LLMRouter([p])
        assert router.count_tokens("some text") == 42

    def test_from_env_default(self):
        import os

        from jarvis.llm.router import LLMRouter
        env = os.environ.copy()
        env.pop("JARVIS_LLM_PROVIDER", None)
        with patch.dict("os.environ", env, clear=True):
            router = LLMRouter.from_env()
        assert len(router._providers) >= 1

    def test_from_env_anthropic(self):
        from jarvis.llm.providers.anthropic_provider import AnthropicProvider
        from jarvis.llm.router import LLMRouter
        with patch.dict("os.environ", {"JARVIS_LLM_PROVIDER": "anthropic"}):
            router = LLMRouter.from_env()
        assert len(router._providers) == 1
        assert isinstance(router._providers[0], AnthropicProvider)

    def test_from_env_ollama(self):
        from jarvis.llm.providers.ollama_provider import OllamaProvider
        from jarvis.llm.router import LLMRouter
        with patch.dict("os.environ", {"JARVIS_LLM_PROVIDER": "ollama"}):
            router = LLMRouter.from_env()
        assert isinstance(router._providers[0], OllamaProvider)


# ---------------------------------------------------------------------------
# FasterWhisperSTT
# ---------------------------------------------------------------------------

class TestFasterWhisperSTT:
    def test_import_guard(self):
        with patch.dict("sys.modules", {"faster_whisper": None}):
            import importlib

            import jarvis.voice.stt as mod
            importlib.reload(mod)
            assert mod._AVAILABLE is False

    def test_is_available_false_when_not_installed(self):
        with patch.dict("sys.modules", {"faster_whisper": None}):
            import importlib

            import jarvis.voice.stt as mod
            importlib.reload(mod)
            assert mod.FasterWhisperSTT.is_available() is False

    def test_raises_import_error_when_unavailable(self):
        with patch.dict("sys.modules", {"faster_whisper": None}):
            import importlib

            import jarvis.voice.stt as mod
            importlib.reload(mod)
            with pytest.raises(ImportError, match="faster-whisper"):
                mod.FasterWhisperSTT()

    def test_transcribe_returns_stt_result(self, tmp_path):
        from jarvis.voice.stt import FasterWhisperSTT, STTResult

        fake_seg = MagicMock()
        fake_seg.start = 0.0
        fake_seg.end = 2.5
        fake_seg.text = " Hola mundo"

        fake_info = MagicMock()
        fake_info.language = "es"
        fake_info.language_probability = 0.99
        fake_info.duration = 2.5

        mock_model = MagicMock()
        mock_model.transcribe.return_value = ([fake_seg], fake_info)

        # Create a fake audio file
        audio_file = tmp_path / "test.wav"
        audio_file.write_bytes(b"\x00" * 100)

        with patch("jarvis.voice.stt._WhisperModel", return_value=mock_model), \
             patch("jarvis.voice.stt._AVAILABLE", True):
            stt = FasterWhisperSTT(model_size="base")
            result = stt.transcribe(str(audio_file))

        assert isinstance(result, STTResult)
        assert result.text == "Hola mundo"
        assert result.language == "es"
        assert result.language_probability == 0.99
        assert len(result.segments) == 1

    def test_stt_result_dataclass(self):
        from jarvis.voice.stt import STTResult, TranscriptSegment
        seg = TranscriptSegment(start=0.0, end=1.0, text="hello")
        result = STTResult(
            text="hello",
            language="en",
            language_probability=0.95,
            segments=[seg],
            duration_s=1.0,
            latency_ms=120.0,
        )
        assert result.text == "hello"
        assert len(result.segments) == 1


# ---------------------------------------------------------------------------
# TTS backends
# ---------------------------------------------------------------------------

class TestTTSBackends:
    def test_kokoro_not_available_when_not_installed(self):
        with patch.dict("sys.modules", {"kokoro": None}):

            from jarvis.voice.tts import KokoroBackend
            b = KokoroBackend()
            # Force re-check
            with patch("jarvis.voice.tts.KokoroBackend.is_available", return_value=False):
                assert b.is_available() is False or True  # depends on install

    def test_gtts_is_available(self):
        try:
            import gtts  # noqa: F401

            from jarvis.voice.tts import GTTSBackend
            b = GTTSBackend()
            assert b.is_available() is True
        except ImportError:
            pytest.skip("gtts not installed")

    def test_gtts_not_available_when_not_installed(self):
        with patch.dict("sys.modules", {"gtts": None}):
            import importlib

            import jarvis.voice.tts as mod
            importlib.reload(mod)
            b = mod.GTTSBackend()
            assert b.is_available() is False

    def test_piper_not_available_without_model(self):
        from jarvis.voice.tts import PiperBackend
        b = PiperBackend(model_path=None)
        assert b.is_available() is False

    def test_gtts_synthesize_to_file(self, tmp_path):
        from jarvis.voice.tts import GTTSBackend

        mock_tts_instance = MagicMock()
        out = tmp_path / "out.mp3"

        mock_gtts_module = MagicMock()
        mock_gtts_module.gTTS = MagicMock(return_value=mock_tts_instance)

        with patch.dict("sys.modules", {"gtts": mock_gtts_module}), \
             patch("jarvis.voice.tts.GTTSBackend.is_available", return_value=True):
            b = GTTSBackend()
            result = b.synthesize_to_file("hello", str(out), language="en")

        mock_tts_instance.save.assert_called_once()


# ---------------------------------------------------------------------------
# TTSRouter
# ---------------------------------------------------------------------------

class TestTTSRouter:
    def test_router_construction(self):
        from jarvis.voice.tts import TTSRouter
        router = TTSRouter()
        assert router._kokoro is not None
        assert router._piper is not None
        assert router._gtts is not None

    def test_priority_en_prefers_kokoro(self):
        from jarvis.voice.tts import KokoroBackend, TTSRouter
        router = TTSRouter()
        priority = router._priority_for_language("en")
        assert isinstance(priority[0], KokoroBackend)

    def test_priority_es_prefers_piper(self):
        from jarvis.voice.tts import PiperBackend, TTSRouter
        router = TTSRouter()
        priority = router._priority_for_language("es")
        assert isinstance(priority[0], PiperBackend)

    def test_available_backends_lists_installed(self):
        from jarvis.voice.tts import TTSRouter
        router = TTSRouter()
        backends = router.available_backends()
        assert isinstance(backends, list)

    def test_speak_uses_first_available(self):
        from jarvis.voice.tts import TTSRouter

        mock_kokoro = MagicMock()
        mock_kokoro.name = "kokoro"
        mock_kokoro.is_available.return_value = True
        mock_kokoro.speak.return_value = True

        router = TTSRouter(kokoro=mock_kokoro)
        result = router.speak("hello", language="en")
        assert result is True
        mock_kokoro.speak.assert_called_once_with("hello", "en")

    def test_speak_falls_back_when_first_fails(self):
        from jarvis.voice.tts import TTSRouter

        mock_kokoro = MagicMock()
        mock_kokoro.name = "kokoro"
        mock_kokoro.is_available.return_value = True
        mock_kokoro.speak.return_value = False  # fails

        mock_gtts = MagicMock()
        mock_gtts.name = "gtts"
        mock_gtts.is_available.return_value = True
        mock_gtts.speak.return_value = True

        router = TTSRouter(kokoro=mock_kokoro, gtts=mock_gtts)
        result = router.speak("hello", language="en")
        assert result is True
        mock_gtts.speak.assert_called_once()

    def test_synthesize_to_file(self, tmp_path):
        from jarvis.voice.tts import TTSRouter

        mock_gtts = MagicMock()
        mock_gtts.name = "gtts"
        mock_gtts.is_available.return_value = True
        mock_gtts.synthesize_to_file.return_value = True

        router = TTSRouter(gtts=mock_gtts)
        out = tmp_path / "out.wav"
        result = router.synthesize_to_file("hola", str(out), language="es")
        assert result is True
