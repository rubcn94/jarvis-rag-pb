"""Voice Output Layer - TTS with multiple backend support.

Supports:
- pyttsx3 (offline, cross-platform)
- gTTS (Google TTS, online)
- ElevenLabs (premium, online)
- Windows SAPI (native)
"""
import logging
import threading
from enum import Enum

logger = logging.getLogger(__name__)


class TTSBackend(Enum):
    """Text-to-Speech backend options."""
    PYTTSX3 = "pyttsx3"           # Offline, cross-platform
    GTTS = "gtts"                 # Google TTS, online
    ELEVENLABS = "elevenlabs"     # Premium, online
    WINDOWS_SAPI = "windows_sapi" # Native Windows


class VoiceOutput:
    """Multi-backend Text-to-Speech engine.

    Supports multiple TTS backends with automatic fallback:
    1. pyttsx3 (offline, default)
    2. gTTS (Google TTS, online)
    3. ElevenLabs (premium, online)
    4. Windows SAPI (native)
    """

    def __init__(
        self,
        backend: TTSBackend = TTSBackend.PYTTSX3,
        voice: str = "spanish",
        rate: int = 150,
        volume: float = 1.0
    ):
        """
        Initialize TTS engine.

        Args:
            backend: TTS backend to use
            voice: Voice identifier or language code
            rate: Speech rate (words per minute)
            volume: Volume level (0.0 to 1.0)
        """
        self.backend = backend
        self.voice_id = voice
        self.rate = rate
        self.volume = volume
        self.engine = None
        self.is_speaking = False
        self._temp_audio_files = []

        logger.info(f"Initializing VoiceOutput: {backend.value}")

    def load_engine(self):
        """Lazy load TTS engine."""
        if self.engine is not None:
            return

        if self.backend == TTSBackend.PYTTSX3:
            self._load_pyttsx3()
        elif self.backend == TTSBackend.GTTS:
            self._load_gtts()
        elif self.backend == TTSBackend.ELEVENLABS:
            self._load_elevenlabs()
        elif self.backend == TTSBackend.WINDOWS_SAPI:
            self._load_windows_sapi()
        else:
            raise ValueError(f"Unknown TTS backend: {self.backend}")

    def _load_pyttsx3(self):
        """Load pyttsx3 offline TTS."""
        try:
            import pyttsx3
            self.engine = pyttsx3.init()
            self.engine.setProperty('rate', self.rate)
            self.engine.setProperty('volume', self.volume)

            # Try to set voice by language
            voices = self.engine.getProperty('voices')
            target_language = self.voice_id.lower()

            for voice in voices:
                voice_name_lower = voice.name.lower()
                if (target_language in voice_name_lower or
                    (target_language == 'spanish' and 'español' in voice_name_lower)):
                    self.engine.setProperty('voice', voice.id)
                    logger.info(f"Using voice: {voice.name}")
                    break

            logger.info("pyttsx3 engine loaded")
        except ImportError:
            logger.error("pyttsx3 not installed. Install with: pip install pyttsx3")
            raise
        except Exception as e:
            logger.error(f"Failed to load pyttsx3: {e}")
            raise

    def _load_gtts(self):
        """Load Google TTS."""
        try:
            from gtts import gTTS
            # gTTS doesn't need initialization, just verify import
            self.engine = "gtts_loaded"
            logger.info("gTTS engine loaded")
        except ImportError:
            logger.error("gTTS not installed. Install with: pip install gtts")
            raise
        except Exception as e:
            logger.error(f"Failed to load gTTS: {e}")
            raise

    def _load_windows_sapi(self):
        """Load Windows SAPI TTS."""
        try:
            import win32com.client
            self.engine = win32com.client.Dispatch("SAPI.SpVoice")
            self.engine.Rate = (self.rate - 150) // 10  # Convert to SAPI scale (-10 to 10)
            self.engine.Volume = int(self.volume * 100)  # 0-100 scale
            logger.info("Windows SAPI engine loaded")
        except ImportError:
            logger.error("pywin32 not installed. Install with: pip install pywin32")
            raise
        except Exception as e:
            logger.error(f"Failed to load Windows SAPI: {e}")
            raise

    def _load_elevenlabs(self):
        """Load ElevenLabs online TTS."""
        try:
            import os

            from elevenlabs import set_api_key, voices

            api_key = os.getenv("ELEVENLABS_API_KEY")
            if not api_key:
                raise ValueError("ELEVENLABS_API_KEY not set")

            set_api_key(api_key)
            logger.info("ElevenLabs engine loaded")
        except ImportError:
            logger.error("elevenlabs not installed. Install with: pip install elevenlabs")
            raise
        except Exception as e:
            logger.error(f"Failed to load ElevenLabs: {e}")
            raise

    def speak(self, text: str, block: bool = True, save_audio: str | None = None):
        """
        Speak text.

        Args:
            text: Text to speak
            block: Wait for speech to complete (True) or async (False)
            save_audio: Optional path to save audio file
        """
        if not text or not text.strip():
            return

        self.load_engine()

        if self.backend == TTSBackend.PYTTSX3:
            self._speak_pyttsx3(text, block, save_audio)
        elif self.backend == TTSBackend.GTTS:
            self._speak_gtts(text, block, save_audio)
        elif self.backend == TTSBackend.ELEVENLABS:
            self._speak_elevenlabs(text, block, save_audio)
        elif self.backend == TTSBackend.WINDOWS_SAPI:
            self._speak_windows_sapi(text, block, save_audio)

    def _speak_pyttsx3(self, text: str, block: bool, save_audio: str | None):
        """Speak using pyttsx3."""
        def speak_func():
            self.is_speaking = True
            logger.info(f"Speaking: {text[:50]}...")

            if save_audio:
                self.engine.save_to_file(text, save_audio)
                self.engine.runAndWait()
                logger.info(f"Audio saved to: {save_audio}")
            else:
                self.engine.say(text)
                self.engine.runAndWait()

            self.is_speaking = False

        if block:
            speak_func()
        else:
            thread = threading.Thread(target=speak_func, daemon=True)
            thread.start()

    def _speak_gtts(self, text: str, block: bool, save_audio: str | None):
        """Speak using Google TTS."""
        def speak_func():
            try:
                import os
                import tempfile

                from gtts import gTTS

                self.is_speaking = True
                logger.info(f"Speaking: {text[:50]}...")

                # Create TTS
                tts = gTTS(text=text, lang=self.voice_id if len(self.voice_id) == 2 else 'es')

                # Save to file
                if save_audio:
                    audio_file = save_audio
                else:
                    # Create temp file
                    fd, audio_file = tempfile.mkstemp(suffix='.mp3')
                    os.close(fd)
                    self._temp_audio_files.append(audio_file)

                tts.save(audio_file)

                # Play audio
                if not save_audio:
                    self._play_audio_file(audio_file)

                self.is_speaking = False

            except Exception as e:
                logger.error(f"gTTS speech failed: {e}")
                self.is_speaking = False

        if block:
            speak_func()
        else:
            thread = threading.Thread(target=speak_func, daemon=True)
            thread.start()

    def _speak_windows_sapi(self, text: str, block: bool, save_audio: str | None):
        """Speak using Windows SAPI."""
        def speak_func():
            self.is_speaking = True
            logger.info(f"Speaking: {text[:50]}...")

            if save_audio:
                # Save to WAV file
                import win32com.client
                stream = win32com.client.Dispatch("SAPI.SpFileStream")
                stream.Open(save_audio, 3)  # 3 = SSFMCreateForWrite
                self.engine.AudioOutputStream = stream
                self.engine.Speak(text)
                stream.Close()
                logger.info(f"Audio saved to: {save_audio}")
            else:
                self.engine.Speak(text)

            self.is_speaking = False

        if block:
            speak_func()
        else:
            thread = threading.Thread(target=speak_func, daemon=True)
            thread.start()

    def _speak_elevenlabs(self, text: str, block: bool, save_audio: str | None):
        """Speak using ElevenLabs."""
        def speak_func():
            try:
                from elevenlabs import generate, play
                from elevenlabs import save as elevenlabs_save

                self.is_speaking = True
                logger.info(f"Speaking: {text[:50]}...")

                audio = generate(
                    text=text,
                    voice=self.voice_id,
                    model="eleven_multilingual_v2"
                )

                if save_audio:
                    elevenlabs_save(audio, save_audio)
                    logger.info(f"Audio saved to: {save_audio}")
                else:
                    play(audio)

                self.is_speaking = False
            except Exception as e:
                logger.error(f"ElevenLabs speech failed: {e}")
                self.is_speaking = False

        if block:
            speak_func()
        else:
            thread = threading.Thread(target=speak_func, daemon=True)
            thread.start()

    def _play_audio_file(self, audio_file: str):
        """Play audio file using system player."""
        try:
            import platform
            import subprocess

            system = platform.system()

            if system == "Windows":
                import os
                os.startfile(audio_file)
            elif system == "Darwin":  # macOS
                subprocess.call(['open', audio_file])
            else:  # Linux
                subprocess.call(['xdg-open', audio_file])

        except Exception as e:
            logger.error(f"Failed to play audio: {e}")

    def stop(self):
        """Stop current speech."""
        if self.backend == TTSBackend.PYTTSX3 and self.engine:
            self.engine.stop()
        elif self.backend == TTSBackend.WINDOWS_SAPI and self.engine:
            self.engine.Speak("", 2)  # 2 = SVSFPurgeBeforeSpeak (stop current)

        self.is_speaking = False
        logger.info("Speech stopped")

    def cleanup(self):
        """Cleanup temporary files."""
        import os
        for temp_file in self._temp_audio_files:
            try:
                if os.path.exists(temp_file):
                    os.remove(temp_file)
            except Exception as e:
                logger.debug(f"Failed to remove temp file {temp_file}: {e}")

        self._temp_audio_files.clear()

    def get_available_voices(self) -> list[str]:
        """Get list of available voices for current backend.

        Returns:
            List of voice identifiers/names
        """
        self.load_engine()

        if self.backend == TTSBackend.PYTTSX3:
            import pyttsx3
            engine = pyttsx3.init()
            voices = engine.getProperty('voices')
            return [voice.name for voice in voices]

        elif self.backend == TTSBackend.GTTS:
            # gTTS supports language codes
            return ['es', 'en', 'fr', 'de', 'it', 'pt', 'ru', 'zh', 'ja', 'ko']

        elif self.backend == TTSBackend.WINDOWS_SAPI:
            import win32com.client
            engine = win32com.client.Dispatch("SAPI.SpVoice")
            voices = engine.GetVoices()
            return [voices.Item(i).GetDescription() for i in range(voices.Count)]

        elif self.backend == TTSBackend.ELEVENLABS:
            try:
                from elevenlabs import voices
                voice_list = voices()
                return [voice.name for voice in voice_list]
            except Exception as e:
                logger.error(f"Failed to get ElevenLabs voices: {e}")
                return []

        return []
