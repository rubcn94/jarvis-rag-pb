"""Document loading for multiple formats."""
from pathlib import Path

import PyPDF2
from bs4 import BeautifulSoup


class DocumentLoader:
    """Load and extract text from various document formats."""

    @staticmethod
    def load(file_path: str) -> str:
        """Load document and return raw text."""
        path = Path(file_path)

        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        suffix = path.suffix.lower()

        # Programming files - treat as text
        programming_exts = {
            '.py', '.js', '.ts', '.java', '.cpp', '.c', '.h', '.cs',
            '.go', '.rs', '.rb', '.php', '.sh', '.jsx', '.tsx', '.bash',
            '.css', '.scss', '.sass', '.less'
        }

        # Config files - treat as text
        config_exts = {'.yaml', '.yml', '.xml', '.toml', '.ini', '.cfg', '.conf'}

        if suffix == ".txt":
            return DocumentLoader._load_txt(path)
        elif suffix == ".md":
            return DocumentLoader._load_txt(path)  # Treat markdown as text
        elif suffix == ".pdf":
            return DocumentLoader._load_pdf(path)
        elif suffix in [".html", ".htm"]:
            return DocumentLoader._load_html(path)
        elif suffix == ".json":
            return DocumentLoader._load_json(path)
        elif suffix == ".web":
            # Special format for scraped web content
            return DocumentLoader._load_txt(path)
        elif suffix in programming_exts:
            # Programming files - load as text with UTF-8 encoding
            return DocumentLoader._load_txt(path)
        elif suffix in config_exts:
            # Config files - load as text with UTF-8 encoding
            return DocumentLoader._load_txt(path)
        else:
            raise ValueError(f"Unsupported file format: {suffix}")

    @staticmethod
    def load_from_text(text: str, metadata: dict = None) -> dict:
        """Load content directly from text string.

        Args:
            text: Text content
            metadata: Optional metadata dictionary

        Returns:
            Dictionary with text and metadata
        """
        return {
            'text': text,
            'metadata': metadata or {}
        }

    @staticmethod
    def _load_txt(path: Path) -> str:
        """Load plain text file."""
        with open(path, encoding="utf-8") as f:
            return f.read()

    @staticmethod
    def _load_pdf(path: Path) -> str:
        """Load PDF and extract text."""
        text = []
        with open(path, "rb") as f:
            reader = PyPDF2.PdfReader(f)
            for page in reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text.append(page_text)
        return "\n".join(text)

    @staticmethod
    def _load_html(path: Path) -> str:
        """Load HTML and extract text content (including script content)."""
        with open(path, encoding="utf-8", errors="ignore") as f:
            soup = BeautifulSoup(f.read(), "html.parser")

            # Extract script content first (for embedded JSON/data)
            script_content = []
            for script in soup.find_all("script"):
                if script.string:  # Solo si tiene contenido
                    script_content.append(script.string)

            # Remove style elements only (keep scripts for now)
            for style in soup(["style"]):
                style.decompose()

            # Get visible text
            text = soup.get_text()

            # Add script content at the end
            if script_content:
                text += "\n\n=== EMBEDDED SCRIPTS ===\n\n"
                text += "\n\n".join(script_content)

            # Clean up whitespace
            lines = (line.strip() for line in text.splitlines())
            chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
            text = '\n'.join(chunk for chunk in chunks if chunk)

            return text

    @staticmethod
    def _load_json(path: Path) -> str:
        """Load JSON and convert to readable text format."""
        import json

        # Check if file is empty
        if path.stat().st_size == 0:
            raise ValueError(f"Empty JSON file: {path.name}")

        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON in {path.name}: {str(e)}")

        def json_to_text(obj, indent=0):
            """Recursively convert JSON to readable text."""
            lines = []
            prefix = "  " * indent

            if isinstance(obj, dict):
                for key, value in obj.items():
                    if isinstance(value, (dict, list)):
                        lines.append(f"{prefix}{key}:")
                        lines.extend(json_to_text(value, indent + 1))
                    else:
                        lines.append(f"{prefix}{key}: {value}")

            elif isinstance(obj, list):
                for i, item in enumerate(obj):
                    if isinstance(item, (dict, list)):
                        lines.append(f"{prefix}Item {i+1}:")
                        lines.extend(json_to_text(item, indent + 1))
                    else:
                        lines.append(f"{prefix}- {item}")

            else:
                lines.append(f"{prefix}{obj}")

            return lines

        text_lines = json_to_text(data)
        return '\n'.join(text_lines)

    @staticmethod
    def preprocess(text: str) -> str:
        """Clean and normalize text."""
        # Remove excessive whitespace
        lines = text.split("\n")
        cleaned = []

        for line in lines:
            line = line.strip()
            if line:  # Skip empty lines
                cleaned.append(line)

        # Join with single newline
        text = "\n".join(cleaned)

        # Remove multiple spaces
        import re
        text = re.sub(r" +", " ", text)

        return text
