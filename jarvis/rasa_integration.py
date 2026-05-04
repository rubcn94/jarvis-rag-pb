"""Rasa NLU Integration for JARVIS.

Provides ML-based intent classification and entity extraction
using Rasa's DIET architecture.
"""

import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# Optional Rasa dependency
try:
    from rasa.nlu.model import Interpreter
    from rasa.nlu.train import train
    from rasa.shared.nlu.training_data.loading import load_data
    RASA_AVAILABLE = True
except ImportError:
    RASA_AVAILABLE = False
    logger.warning("Rasa not installed. Install with: pip install rasa")


class RasaNLU:
    """Rasa NLU integration for advanced intent classification."""

    def __init__(self, model_dir: Path | None = None):
        """Initialize Rasa NLU.

        Args:
            model_dir: Directory containing trained Rasa model
        """
        if not RASA_AVAILABLE:
            raise ImportError("Rasa not installed. Install with: pip install rasa")

        self.model_dir = model_dir or Path(__file__).parent.parent / "rasa" / "models"
        self.config_path = Path(__file__).parent.parent / "rasa" / "config.yml"
        self.data_path = Path(__file__).parent.parent / "rasa" / "data"
        self.interpreter = None

        logger.info(f"Rasa NLU initialized. Model dir: {self.model_dir}")

    async def load_model(self):
        """Load trained Rasa model asynchronously."""
        if not self.model_dir.exists():
            logger.warning(f"Model directory not found: {self.model_dir}")
            logger.info("Train model first with: rasa train nlu")
            return False

        # Find latest model
        models = list(self.model_dir.glob("*.tar.gz"))
        if not models:
            logger.warning("No trained models found")
            return False

        latest_model = max(models, key=lambda p: p.stat().st_mtime)
        logger.info(f"Loading model: {latest_model}")

        try:
            self.interpreter = Interpreter.load(str(latest_model))
            logger.info("Rasa model loaded successfully")
            return True
        except Exception as e:
            logger.error(f"Failed to load model: {e}")
            return False

    async def parse(self, text: str) -> dict[str, Any]:
        """Parse user input and extract intent + entities.

        Args:
            text: User input text

        Returns:
            Dictionary with intent, entities, and confidence
        """
        if self.interpreter is None:
            logger.error("Model not loaded. Call load_model() first")
            return {}

        try:
            result = self.interpreter.parse(text)

            # Extract intent
            intent = result.get("intent", {})
            intent_name = intent.get("name", "")
            confidence = intent.get("confidence", 0.0)

            # Extract entities
            entities = {}
            for entity in result.get("entities", []):
                entity_name = entity.get("entity")
                entity_value = entity.get("value")
                if entity_name and entity_value:
                    entities[entity_name] = entity_value

            logger.info(f"Parsed: {text} → Intent: {intent_name} ({confidence:.2f}), Entities: {entities}")

            return {
                "intent": intent_name,
                "confidence": confidence,
                "entities": entities,
                "raw": result
            }

        except Exception as e:
            logger.error(f"Parse error: {e}")
            return {}

    async def train_model(self):
        """Train new Rasa NLU model."""
        logger.info("Training Rasa NLU model...")

        try:
            # Load training data
            training_data = load_data(str(self.data_path))

            # Train model
            model_path = await train(
                domain=str(Path(__file__).parent.parent / "rasa" / "domain.yml"),
                config=str(self.config_path),
                training_files=str(self.data_path),
                output=str(self.model_dir)
            )

            logger.info(f"Model trained successfully: {model_path}")
            return model_path

        except Exception as e:
            logger.error(f"Training failed: {e}")
            return None

    def get_intent_confidence_threshold(self) -> float:
        """Get minimum confidence threshold for intent classification."""
        return 0.6  # 60% confidence minimum

    def should_fallback(self, confidence: float) -> bool:
        """Check if confidence is too low and should fallback."""
        return confidence < self.get_intent_confidence_threshold()


class JarvisRasaAdapter:
    """Adapter to integrate Rasa NLU with JARVIS orchestrator."""

    def __init__(self):
        """Initialize adapter."""
        self.rasa = None
        self.enabled = RASA_AVAILABLE

        if self.enabled:
            self.rasa = RasaNLU()

    async def initialize(self) -> bool:
        """Initialize and load Rasa model.

        Returns:
            True if successful, False otherwise
        """
        if not self.enabled:
            logger.warning("Rasa not available. Using fallback intent parsing.")
            return False

        success = await self.rasa.load_model()
        if success:
            logger.info("Rasa NLU ready")
        else:
            logger.warning("Rasa model not loaded. Train with: rasa train nlu")

        return success

    async def parse_query(self, query: str) -> dict[str, Any] | None:
        """Parse user query using Rasa NLU.

        Args:
            query: User input text

        Returns:
            Parsed result with intent and entities, or None if fallback
        """
        if not self.enabled or self.rasa is None:
            return None

        result = await self.rasa.parse(query)

        if not result:
            return None

        # Check confidence
        if self.rasa.should_fallback(result.get("confidence", 0.0)):
            logger.info(f"Low confidence ({result.get('confidence'):.2f}), falling back to regex")
            return None

        return result

    def map_to_jarvis_intent(self, rasa_result: dict[str, Any]) -> dict[str, Any]:
        """Map Rasa result to JARVIS intent format with entity mapping.

        Args:
            rasa_result: Parsed result from Rasa

        Returns:
            JARVIS-compatible intent dictionary
        """
        intent = rasa_result.get("intent", "")
        entities = rasa_result.get("entities", {})

        # Map Rasa intents to JARVIS tools
        intent_to_tool = {
            "git_update": "git_update",
            "git_status": "git_status",
            "git_commit": "git_commit",
            "read_file": "read_file",
            "list_directory": "list_directory",
            "find_directory": "find_directory",
            "open_application": "open_application",
            "close_application": "close_application",
            "open_directory": "open_directory",
            "search_files": "search_files",
            "search_content": "search_content",
            "system_info": "system_info",
            "list_processes": "list_processes",
            "rag_ingest": "ingest_document",
            "rag_query": "search_rag",
            "rag_list_docs": "list_rag_docs",
            "rag_stats": "rag_stats",
            "clipboard_copy": "clipboard",
            "clipboard_paste": "clipboard",
            "clipboard_history": "clipboard",
            "web_search": "web_browser",
            "web_navigate": "web_browser",
            "email_send": "email",
            "calendar_add": "calendar",
            "screenshot_capture": "screenshot",
            "screenshot_ocr": "screenshot"
        }

        tool = intent_to_tool.get(intent)
        if not tool:
            return {}

        # Map entities to tool-specific parameters
        tool_params = self._map_entities_to_tool_params(tool, entities, intent)

        # Build JARVIS intent
        jarvis_intent = {
            "type": "tool_execution",
            "params": {
                "tool": tool,
                "confidence": rasa_result.get("confidence", 0.0),
                **tool_params  # Add mapped tool-specific params
            }
        }

        return jarvis_intent

    def _map_entities_to_tool_params(
        self,
        tool: str,
        entities: dict[str, str],
        intent: str
    ) -> dict[str, Any]:
        """Map Rasa entities to tool-specific parameters.

        Args:
            tool: JARVIS tool name
            entities: Extracted entities from Rasa
            intent: Original Rasa intent

        Returns:
            Dictionary of tool-specific parameters
        """
        params = {}

        # Git operations
        if tool == "git_update":
            if "repository_name" in entities:
                params["query"] = f"actualiza {entities['repository_name']}"
            if "git_operation" in entities:
                params["operation"] = entities["git_operation"]

        elif tool == "git_commit":
            if "git_message" in entities:
                params["message"] = entities["git_message"]

        # File operations
        elif tool == "read_file":
            if "file_path" in entities:
                params["path"] = entities["file_path"]

        elif tool == "find_directory":
            if "directory_path" in entities:
                params["directory_name"] = entities["directory_path"]

        elif tool == "list_directory":
            if "directory_path" in entities:
                params["path"] = entities["directory_path"]
            if "file_pattern" in entities:
                params["pattern"] = entities["file_pattern"]
            if "file_extension" in entities:
                params["pattern"] = f"*{entities['file_extension']}"

        # Application control
        elif tool == "open_application":
            if "app_name" in entities:
                params["app_name"] = entities["app_name"]
            if "site_name" in entities:
                params["site_name"] = entities["site_name"]
            if "url" in entities:
                params["args"] = entities["url"]

        elif tool == "close_application":
            if "app_name" in entities:
                params["app_name"] = entities["app_name"]

        # Search operations
        elif tool == "search_files":
            if "file_pattern" in entities:
                params["pattern"] = entities["file_pattern"]
            if "file_extension" in entities:
                params["extension"] = entities["file_extension"]

        elif tool == "search_content":
            if "search_query" in entities:
                params["query"] = entities["search_query"]

        # RAG operations
        elif tool == "ingest_document":
            if "file_path" in entities:
                params["file_paths"] = [entities["file_path"]]

        elif tool == "search_rag":
            if "search_query" in entities:
                params["query"] = entities["search_query"]

        # Clipboard
        elif tool == "clipboard":
            if intent == "clipboard_copy" and "message_body" in entities:
                params["operation"] = "copy"
                params["text"] = entities["message_body"]
            elif intent == "clipboard_paste":
                params["operation"] = "paste"
            elif intent == "clipboard_history":
                params["operation"] = "history"

        # Web operations
        elif tool == "web_browser":
            if intent == "web_search":
                params["operation"] = "search"
                if "search_query" in entities:
                    params["query"] = entities["search_query"]
            elif intent == "web_navigate":
                params["operation"] = "navigate"
                if "url" in entities:
                    params["url"] = entities["url"]
                elif "site_name" in entities:
                    params["url"] = f"https://www.{entities['site_name']}.com"

        # Email
        elif tool == "email":
            if "email_address" in entities:
                params["to"] = entities["email_address"]
            if "subject" in entities:
                params["subject"] = entities["subject"]
            if "message_body" in entities:
                params["body"] = entities["message_body"]

        # Calendar
        elif tool == "calendar":
            if "message_body" in entities:
                params["title"] = entities["message_body"]
            if "due_date" in entities:
                params["due_date"] = entities["due_date"]
            if "priority" in entities:
                params["priority"] = entities["priority"]

        return params


# Singleton instance
_adapter = None


def get_rasa_adapter() -> JarvisRasaAdapter:
    """Get global Rasa adapter instance."""
    global _adapter
    if _adapter is None:
        _adapter = JarvisRasaAdapter()
    return _adapter
