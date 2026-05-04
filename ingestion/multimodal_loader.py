"""Multi-modal document loading for images and audio."""

import base64
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

# Optional dependencies
try:
    from PIL import Image
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False
    logger.warning("PIL not available. Image processing disabled.")

try:
    import pytesseract
    PYTESSERACT_AVAILABLE = True
except ImportError:
    PYTESSERACT_AVAILABLE = False
    logger.warning("pytesseract not available. OCR disabled.")

try:
    import speech_recognition as sr
    SR_AVAILABLE = True
except ImportError:
    SR_AVAILABLE = False
    logger.warning("speech_recognition not available. Audio transcription disabled.")


class MultiModalLoader:
    """Load and extract content from images and audio files."""

    SUPPORTED_IMAGE_FORMATS = ['.png', '.jpg', '.jpeg', '.gif', '.bmp', '.tiff', '.webp']
    SUPPORTED_AUDIO_FORMATS = ['.wav', '.mp3', '.flac', '.ogg', '.m4a']

    @staticmethod
    def load(file_path: str, extract_text: bool = True) -> dict:
        """
        Load multi-modal content.

        Args:
            file_path: Path to file
            extract_text: Whether to extract text from images/audio

        Returns:
            Dictionary with content and metadata
        """
        path = Path(file_path)

        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        suffix = path.suffix.lower()

        if suffix in MultiModalLoader.SUPPORTED_IMAGE_FORMATS:
            return MultiModalLoader._load_image(path, extract_text)
        elif suffix in MultiModalLoader.SUPPORTED_AUDIO_FORMATS:
            return MultiModalLoader._load_audio(path, extract_text)
        else:
            raise ValueError(f"Unsupported multi-modal format: {suffix}")

    @staticmethod
    def is_supported(file_path: str) -> bool:
        """Check if file format is supported."""
        suffix = Path(file_path).suffix.lower()
        return (suffix in MultiModalLoader.SUPPORTED_IMAGE_FORMATS or
                suffix in MultiModalLoader.SUPPORTED_AUDIO_FORMATS)

    @staticmethod
    def _load_image(path: Path, extract_text: bool) -> dict:
        """Load image file with optional OCR."""
        if not PIL_AVAILABLE:
            raise ImportError("PIL/Pillow not installed. Install with: pip install Pillow")

        # Load image
        image = Image.open(path)

        # Basic metadata
        result = {
            'type': 'image',
            'path': str(path),
            'format': image.format,
            'size': image.size,
            'mode': image.mode,
            'text': ''
        }

        # Extract text via OCR if requested
        if extract_text:
            if PYTESSERACT_AVAILABLE:
                try:
                    text = pytesseract.image_to_string(image)
                    result['text'] = text.strip()
                    result['ocr_performed'] = True

                    # Get word-level data
                    data = pytesseract.image_to_data(image, output_type=pytesseract.Output.DICT)
                    result['word_count'] = len([w for w in data['text'] if w.strip()])
                except Exception as e:
                    logger.error(f"OCR failed: {e}")
                    result['ocr_error'] = str(e)
                    result['ocr_performed'] = False
            else:
                result['ocr_performed'] = False
                result['ocr_error'] = "pytesseract not available"

        # Encode image as base64 for embedding (optional)
        # This allows storing image data in vector DB
        try:
            import io
            buffer = io.BytesIO()
            image.save(buffer, format=image.format or 'PNG')
            result['base64'] = base64.b64encode(buffer.getvalue()).decode()
        except Exception as e:
            logger.warning(f"Failed to encode image: {e}")

        return result

    @staticmethod
    def _load_audio(path: Path, extract_text: bool) -> dict:
        """Load audio file with optional transcription."""
        result = {
            'type': 'audio',
            'path': str(path),
            'format': path.suffix[1:],
            'text': ''
        }

        # Extract text via speech recognition if requested
        if extract_text:
            if SR_AVAILABLE:
                try:
                    recognizer = sr.Recognizer()

                    # Convert to WAV if needed
                    if path.suffix.lower() == '.wav':
                        audio_file = path
                    else:
                        # For non-WAV, user needs to convert first
                        # or we could add pydub support here
                        result['transcription_error'] = "Only WAV format supported. Convert first."
                        result['transcription_performed'] = False
                        return result

                    with sr.AudioFile(str(audio_file)) as source:
                        audio_data = recognizer.record(source)

                    # Transcribe using Google Speech Recognition
                    text = recognizer.recognize_google(audio_data)
                    result['text'] = text
                    result['transcription_performed'] = True

                except sr.UnknownValueError:
                    result['transcription_error'] = "Speech unintelligible"
                    result['transcription_performed'] = False
                except sr.RequestError as e:
                    result['transcription_error'] = f"API error: {e}"
                    result['transcription_performed'] = False
                except Exception as e:
                    logger.error(f"Transcription failed: {e}")
                    result['transcription_error'] = str(e)
                    result['transcription_performed'] = False
            else:
                result['transcription_performed'] = False
                result['transcription_error'] = "speech_recognition not available"

        return result

    @staticmethod
    def extract_searchable_text(content: dict) -> str:
        """
        Extract searchable text from multi-modal content.

        Args:
            content: Content dictionary from load()

        Returns:
            Searchable text string
        """
        text_parts = []

        # Add extracted text
        if content.get('text'):
            text_parts.append(content['text'])

        # Add metadata as searchable text
        if content['type'] == 'image':
            text_parts.append(f"Image file: {Path(content['path']).name}")
            text_parts.append(f"Format: {content.get('format', 'unknown')}")
            text_parts.append(f"Size: {content.get('size', 'unknown')}")
        elif content['type'] == 'audio':
            text_parts.append(f"Audio file: {Path(content['path']).name}")
            text_parts.append(f"Format: {content.get('format', 'unknown')}")

        return ' '.join(text_parts)


class MultiModalEmbedder:
    """Embed multi-modal content using CLIP or similar models."""

    def __init__(self, model_name: str = "openai/clip-vit-base-patch32"):
        """
        Initialize multi-modal embedder.

        Args:
            model_name: HuggingFace model name for multi-modal embeddings
        """
        self.model_name = model_name
        self._model = None
        self._processor = None

    @property
    def model(self):
        """Lazy load model."""
        if self._model is None:
            try:
                from transformers import CLIPModel, CLIPProcessor
                self._processor = CLIPProcessor.from_pretrained(self.model_name)
                self._model = CLIPModel.from_pretrained(self.model_name)
            except ImportError:
                raise ImportError(
                    "transformers not installed. Install with: pip install transformers"
                )
        return self._model

    def embed_image(self, image_path: str) -> list[float]:
        """
        Embed image using CLIP.

        Args:
            image_path: Path to image

        Returns:
            Embedding vector
        """
        if not PIL_AVAILABLE:
            raise ImportError("PIL required for image embedding")

        image = Image.open(image_path)
        inputs = self._processor(images=image, return_tensors="pt")
        image_features = self.model.get_image_features(**inputs)
        return image_features[0].detach().numpy().tolist()

    def embed_text(self, text: str) -> list[float]:
        """
        Embed text using CLIP.

        Args:
            text: Text to embed

        Returns:
            Embedding vector
        """
        inputs = self._processor(text=[text], return_tensors="pt")
        text_features = self.model.get_text_features(**inputs)
        return text_features[0].detach().numpy().tolist()
