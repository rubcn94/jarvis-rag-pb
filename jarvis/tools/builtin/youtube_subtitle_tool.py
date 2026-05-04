"""YouTube Subtitle Download Tool - Download subtitles from YouTube videos."""

import logging
import os
import re
from datetime import datetime
from pathlib import Path

from ...security.security_manager import Permission
from ..base_tool import BaseTool
from ..tool_registry import ParameterType, ToolParameter, ToolResult

logger = logging.getLogger(__name__)

# Try importing dependencies
try:
    from youtube_transcript_api import YouTubeTranscriptApi
    try:
        from youtube_transcript_api._errors import TranscriptsDisabled, NoTranscriptFound
    except ImportError:
        # Older versions use different import path
        try:
            from youtube_transcript_api.exceptions import TranscriptsDisabled, NoTranscriptFound
        except ImportError:
            TranscriptsDisabled = Exception
            NoTranscriptFound = Exception
    TRANSCRIPT_API_AVAILABLE = True
except ImportError:
    TRANSCRIPT_API_AVAILABLE = False
    TranscriptsDisabled = Exception
    NoTranscriptFound = Exception

try:
    import yt_dlp
    YT_DLP_AVAILABLE = True
except ImportError:
    YT_DLP_AVAILABLE = False


class YouTubeSubtitleTool(BaseTool):
    """Download YouTube video subtitles/transcripts.

    Supports:
    - Auto-generated subtitles
    - Manual subtitles
    - Multiple languages (es, en, auto)
    - Saves as clean TXT files
    """

    # Default output directory
    DEFAULT_OUTPUT_DIR = Path.home() / "Documents" / "YouTube_Transcripts"

    @property
    def name(self) -> str:
        return "download_youtube_subtitle"

    @property
    def description(self) -> str:
        return "Descarga subtítulos de YouTube (español preferido, inglés si no hay español). Incluye auto-generados. Ej: 'descarga subtítulos de [URL]'"

    def parameters(self) -> list:
        return [
            ToolParameter(
                name="url",
                type=ParameterType.STRING,
                description="URL del video de YouTube",
                required=True
            ),
            ToolParameter(
                name="output_dir",
                type=ParameterType.PATH,
                description="Directorio donde guardar el archivo. Default: ~/Documents/YouTube_Transcripts",
                required=False
            ),
        ]

    @property
    def required_permission(self) -> Permission:
        return Permission.WRITE

    @property
    def category(self) -> str:
        return "media"

    def _extract_video_id(self, url: str) -> str | None:
        """Extract video ID from YouTube URL.

        Supports:
        - https://www.youtube.com/watch?v=VIDEO_ID
        - https://youtu.be/VIDEO_ID
        - https://youtube.com/embed/VIDEO_ID
        - https://m.youtube.com/watch?v=VIDEO_ID
        """
        patterns = [
            r'(?:youtube\.com\/watch\?v=|youtu\.be\/|youtube\.com\/embed\/|m\.youtube\.com\/watch\?v=)([a-zA-Z0-9_-]{11})',
        ]

        for pattern in patterns:
            match = re.search(pattern, url)
            if match:
                return match.group(1)

        return None

    def _get_transcript_via_api(self, video_id: str) -> tuple[str, str] | None:
        """Get transcript using youtube-transcript-api (always Spanish).

        Strategy:
        1. Try Spanish auto-generated transcripts first
        2. Try Spanish manual transcripts
        3. Try English auto-generated transcripts
        4. Try English manual transcripts

        Returns:
            Tuple of (transcript_text, detected_language) or None
        """
        if not TRANSCRIPT_API_AVAILABLE:
            return None

        try:
            # Initialize API and get transcript list
            api = YouTubeTranscriptApi()
            transcript_list = api.list(video_id)

            # Step 1: Try Spanish auto-generated first
            try:
                transcript = transcript_list.find_generated_transcript(['es', 'es-ES', 'es-MX', 'es-419', 'es-US'])
                subtitle_data = transcript.fetch()
                # Format: entry.text (attribute) not entry['text'] (dict)
                transcript_text = "\n".join([entry.text for entry in subtitle_data])
                logger.info(f"✅ Found Spanish auto-generated transcript ({transcript.language_code}) for video {video_id}")
                return transcript_text, transcript.language_code
            except Exception as e:
                logger.debug(f"Spanish auto-generated failed: {e}")
                pass

            # Step 2: Try Spanish manual transcripts
            try:
                transcript = transcript_list.find_manually_created_transcript(['es', 'es-ES', 'es-MX', 'es-419', 'es-US'])
                subtitle_data = transcript.fetch()
                transcript_text = "\n".join([entry.text for entry in subtitle_data])
                logger.info(f"✅ Found Spanish manual transcript ({transcript.language_code}) for video {video_id}")
                return transcript_text, transcript.language_code
            except Exception as e:
                logger.debug(f"Spanish manual failed: {e}")
                pass

            # Step 3: Try English auto-generated
            try:
                transcript = transcript_list.find_generated_transcript(['en', 'en-US', 'en-GB'])
                subtitle_data = transcript.fetch()
                transcript_text = "\n".join([entry.text for entry in subtitle_data])
                logger.info(f"⚠️ Found English auto-generated transcript ({transcript.language_code}) for video {video_id}")
                return transcript_text, transcript.language_code
            except Exception as e:
                logger.debug(f"English auto-generated failed: {e}")
                pass

            # Step 4: Try English manual transcripts
            try:
                transcript = transcript_list.find_manually_created_transcript(['en', 'en-US', 'en-GB'])
                subtitle_data = transcript.fetch()
                transcript_text = "\n".join([entry.text for entry in subtitle_data])
                logger.info(f"⚠️ Found English manual transcript ({transcript.language_code}) for video {video_id}")
                return transcript_text, transcript.language_code
            except Exception as e:
                logger.debug(f"English manual failed: {e}")
                pass

            # No transcripts found
            logger.warning(f"No Spanish or English transcripts found for video {video_id}")
            return None

        except TranscriptsDisabled:
            logger.warning(f"Transcripts disabled for video {video_id}")
            return None
        except Exception as e:
            logger.error(f"Error fetching transcript: {e}")
            return None

    def _get_video_title(self, video_id: str) -> str:
        """Get video title using yt-dlp."""
        if not YT_DLP_AVAILABLE:
            return video_id

        try:
            ydl_opts = {
                'quiet': True,
                'no_warnings': True,
                'skip_download': True,
            }

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=False)
                return info.get('title', video_id)
        except Exception as e:
            logger.debug(f"Could not fetch video title: {e}")
            return video_id

    def _sanitize_filename(self, filename: str) -> str:
        """Sanitize filename for Windows."""
        # Remove invalid characters
        invalid_chars = '<>:"/\\|?*'
        for char in invalid_chars:
            filename = filename.replace(char, '')

        # Limit length
        if len(filename) > 200:
            filename = filename[:200]

        return filename

    def execute(self, url: str, output_dir: str = None) -> ToolResult:
        """Download YouTube subtitle in Spanish.

        Args:
            url: YouTube video URL
            output_dir: Output directory path

        Returns:
            ToolResult with download status
        """
        # Check if dependencies are available
        if not TRANSCRIPT_API_AVAILABLE:
            return ToolResult(
                success=False,
                error="youtube-transcript-api no está instalado. Ejecuta: pip install youtube-transcript-api"
            )

        # Extract video ID
        video_id = self._extract_video_id(url)
        if not video_id:
            return ToolResult(
                success=False,
                error=f"URL de YouTube inválida: {url}"
            )

        logger.info(f"Downloading Spanish subtitle for video {video_id}")

        # Get transcript (Spanish preferred, English fallback)
        result = self._get_transcript_via_api(video_id)
        if not result:
            return ToolResult(
                success=False,
                error="No se encontraron subtítulos para este video.\n"
                      "El video no tiene subtítulos en español ni en inglés (ni manuales ni auto-generados).\n"
                      "Verifica que el video tenga subtítulos disponibles en YouTube."
            )

        transcript_text, _ = result

        # Get video title
        video_title = self._get_video_title(video_id)

        # Setup output directory
        if output_dir:
            output_path = Path(output_dir)
        else:
            output_path = self.DEFAULT_OUTPUT_DIR

        output_path.mkdir(parents=True, exist_ok=True)

        # Generate filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_title = self._sanitize_filename(video_title)
        filename = f"{safe_title}_{timestamp}.txt"
        file_path = output_path / filename

        # Format content
        content = f"""Video: {video_title}
URL: {url}
Video ID: {video_id}
Idioma: Español
Descargado: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

{'=' * 80}

{transcript_text}
"""

        # Save file
        try:
            file_path.write_text(content, encoding='utf-8')
            logger.info(f"Subtitle saved to: {file_path}")

            return ToolResult(
                success=True,
                data={
                    "video_id": video_id,
                    "video_title": video_title,
                    "language": "es",
                    "file_path": str(file_path),
                    "file_size_bytes": file_path.stat().st_size,
                    "transcript_length": len(transcript_text)
                }
            )

        except Exception as e:
            logger.error(f"Error saving file: {e}")
            return ToolResult(
                success=False,
                error=f"Error guardando archivo: {str(e)}"
            )
