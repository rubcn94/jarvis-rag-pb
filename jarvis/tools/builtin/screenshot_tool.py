"""Screenshot and OCR tool for JARVIS."""

import logging
from datetime import datetime
from pathlib import Path

try:
    from PIL import Image, ImageGrab
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

try:
    import pytesseract
    PYTESSERACT_AVAILABLE = True
except ImportError:
    PYTESSERACT_AVAILABLE = False

from ...security.security_manager import Permission
from ..base_tool import BaseTool
from ..tool_registry import ParameterType, ToolParameter, ToolResult

logger = logging.getLogger(__name__)


class ScreenshotTool(BaseTool):
    """Tool for taking screenshots and performing OCR."""

    DEFAULT_SCREENSHOT_DIR = Path.home() / "Pictures" / "JARVIS_Screenshots"

    @property
    def name(self) -> str:
        return "screenshot"

    @property
    def description(self) -> str:
        return "Take screenshots and perform OCR text extraction"

    @property
    def category(self) -> str:
        return "system"

    @property
    def required_permission(self) -> Permission:
        return Permission.EXECUTE  # Screenshot requires elevated permissions

    def parameters(self) -> list[ToolParameter]:
        """Define tool parameters."""
        return [
            ToolParameter(
                name="operation",
                type=ParameterType.STRING,
                description="Operation: 'capture', 'ocr'",
                required=True
            ),
            ToolParameter(
                name="output_path",
                type=ParameterType.STRING,
                description="Output file path for screenshot",
                required=False
            ),
            ToolParameter(
                name="image_path",
                type=ParameterType.STRING,
                description="Input image path for OCR",
                required=False
            ),
            ToolParameter(
                name="bbox",
                type=ParameterType.LIST,
                description="Bounding box for partial screenshot [x1, y1, x2, y2]",
                required=False
            ),
            ToolParameter(
                name="language",
                type=ParameterType.STRING,
                description="OCR language (e.g., 'eng', 'spa')",
                required=False,
                default="eng"
            ),
            ToolParameter(
                name="format",
                type=ParameterType.STRING,
                description="Screenshot format: 'png', 'jpg'",
                required=False,
                default="png"
            )
        ]

    def execute(
        self,
        operation: str,
        output_path: str | None = None,
        image_path: str | None = None,
        bbox: list[int] | None = None,
        language: str = "eng",
        format: str = "png"
    ) -> ToolResult:
        """
        Execute screenshot/OCR operation.

        Args:
            operation: Operation to perform
            output_path: Screenshot output path
            image_path: Image path for OCR
            bbox: Bounding box for partial screenshot
            language: OCR language
            format: Screenshot format

        Returns:
            ToolResult with operation outcome
        """
        try:
            if operation == "capture":
                return self._capture_screenshot(output_path, bbox, format)
            elif operation == "ocr":
                return self._perform_ocr(image_path, language)
            else:
                return ToolResult(
                    success=False,
                    error=f"Unknown operation: {operation}"
                )

        except Exception as e:
            logger.error(f"Screenshot operation failed: {e}", exc_info=True)
            return ToolResult(
                success=False,
                error=f"Screenshot operation failed: {str(e)}"
            )

    def _capture_screenshot(
        self,
        output_path: str | None,
        bbox: list[int] | None,
        format: str
    ) -> ToolResult:
        """Capture a screenshot."""
        if not PIL_AVAILABLE:
            return ToolResult(
                success=False,
                error="PIL/Pillow is not installed. Install with: pip install Pillow"
            )

        try:
            # Capture screenshot
            if bbox and len(bbox) == 4:
                screenshot = ImageGrab.grab(bbox=tuple(bbox))
            else:
                screenshot = ImageGrab.grab()

            # Generate output path if not provided
            if not output_path:
                self.DEFAULT_SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                output_path = str(self.DEFAULT_SCREENSHOT_DIR / f"screenshot_{timestamp}.{format}")

            # Save screenshot
            screenshot.save(output_path, format=format.upper())

            return ToolResult(
                success=True,
                data={
                    "message": f"Screenshot saved to {output_path}",
                    "path": output_path,
                    "size": screenshot.size,
                    "format": format,
                    "bbox": bbox
                }
            )

        except Exception as e:
            logger.error(f"Failed to capture screenshot: {e}", exc_info=True)
            return ToolResult(
                success=False,
                error=f"Failed to capture screenshot: {str(e)}"
            )

    def _perform_ocr(
        self,
        image_path: str | None,
        language: str
    ) -> ToolResult:
        """Perform OCR on an image."""
        if not PIL_AVAILABLE:
            return ToolResult(
                success=False,
                error="PIL/Pillow is not installed. Install with: pip install Pillow"
            )

        if not PYTESSERACT_AVAILABLE:
            return ToolResult(
                success=False,
                error="pytesseract is not installed. Install with: pip install pytesseract"
            )

        if not image_path:
            return ToolResult(
                success=False,
                error="Image path is required for OCR operation"
            )

        try:
            # Open image
            image = Image.open(image_path)

            # Perform OCR
            text = pytesseract.image_to_string(image, lang=language)

            # Get detailed data
            data_dict = pytesseract.image_to_data(image, lang=language, output_type=pytesseract.Output.DICT)
            word_count = len([w for w in data_dict['text'] if w.strip()])

            return ToolResult(
                success=True,
                data={
                    "message": f"OCR completed on {image_path}",
                    "image_path": image_path,
                    "text": text,
                    "text_length": len(text),
                    "word_count": word_count,
                    "language": language
                }
            )

        except FileNotFoundError:
            return ToolResult(
                success=False,
                error=f"Image file not found: {image_path}"
            )
        except Exception as e:
            logger.error(f"Failed to perform OCR: {e}", exc_info=True)
            return ToolResult(
                success=False,
                error=f"Failed to perform OCR: {str(e)}"
            )
