"""JARVIS Orchestrator - Central Controller with Full System Integration.

Coordinates all JARVIS subsystems:
- Security management
- Tool execution (22 built-in tools)
- Global search
- Voice I/O
- RAG pipeline
- Conversation memory
"""
import asyncio
import logging
import os
import re
import sys
import time
import traceback
from pathlib import Path
from typing import Any

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from jarvis.config import JarvisConfig
from jarvis.learning import PatternLearner
from jarvis.memory import ConversationMemory
from jarvis.persistent_memory import PersistentMemory
from jarvis.search import GlobalSearch, SearchMode
from jarvis.security import PermissionLevel, SecurityManager
from jarvis.tools import ToolRegistry
from jarvis.tools.builtin import (
    ClipboardTool,
    CloseApplicationTool,
    DeleteRAGDocTool,
    DriveBulkDownloadTool,
    FindDirectoryTool,
    GetFileInfoTool,
    GetProcessInfoTool,
    GitCommitTool,
    GitStatusTool,
    GitUpdateTool,
    GmailAutoTool,
    HybridSearchTool,
    IngestDocumentTool,
    ListDirectoryTool,
    ListRAGDocsTool,
    OpenApplicationTool,
    OpenClaudeCodeTool,
    OpenConsoleTool,
    OpenDirectoryTool,
    OpenFileTool,
    PatternLearningTool,
    ProcessListTool,
    RAGStatsTool,
    ReadFileTool,
    SearchContentTool,
    SearchFilesTool,
    SearchRAGTool,
    SmartLauncherTool,
    SystemInfoTool,
    YouTubeSubtitleTool,
)
from jarvis.voice_input import STTBackend, VoiceInput, WakeWordDetector
from jarvis.voice_output import TTSBackend, VoiceOutput

# RAG Pipeline (optional)
try:
    from rag_pipeline import RAGPipeline
    RAG_AVAILABLE = True
except ImportError:
    RAG_AVAILABLE = False

logger = logging.getLogger(__name__)


class JarvisOrchestrator:
    """Central orchestrator for JARVIS assistant.

    Example:
        >>> config = JarvisConfig()
        >>> jarvis = JarvisOrchestrator(config)
        >>> response = jarvis.process_query("What is the system memory usage?")
        >>> print(response['answer'])
    """

    def __init__(self, config: JarvisConfig | None = None):
        """Initialize JARVIS orchestrator.

        Args:
            config: Configuration object (uses defaults if None)
        """
        self.config = config or JarvisConfig()
        self._setup_logging()

        # Initialize core components
        logger.info("Initializing JARVIS core components...")

        # Security (centralized for all subsystems)
        # Default to NORMAL permission level
        permission_level = PermissionLevel.NORMAL
        self.security = SecurityManager(
            permission_level=permission_level,
            use_persistent_audit=True
        )
        logger.info(f"Security initialized: {self.security.permission_level.name}")

        # Conversation memory
        self.memory = ConversationMemory(buffer_size=self.config.conversation_buffer_size)

        # Persistent memory (JARVIS.md)
        self.persistent_memory = PersistentMemory()
        logger.info(f"Persistent memory loaded: {self.persistent_memory.memory_file}")

        # Scoped conversation context manager
        from .context import ContextScope, ScopedContextManager
        self.context_manager = ScopedContextManager(decay_minutes=5)
        self.ContextScope = ContextScope  # Make enum accessible
        logger.info("Scoped conversation context manager initialized")

        # Pattern Learning System (NEW)
        self.pattern_learner = PatternLearner(enable_ml=True)
        logger.info("Pattern learning system initialized")

        # RAG Pipeline (lazy loaded) - Initialize BEFORE tool registration
        self._rag_pipeline = None
        self.rag_enabled = self.config.rag_enabled

        # Tool Registry
        self.tool_registry = ToolRegistry(security_manager=self.security)
        self._register_builtin_tools()

        # Global Search
        self.global_search = GlobalSearch(security_manager=self.security)

        # Voice I/O (lazy loaded)
        self.voice_input = None
        self.voice_output = None
        self.wake_word_detector = None

        # Rasa NLU (lazy loaded)
        self.rasa_adapter = None
        self.use_rasa = self.config.use_rasa_nlu if hasattr(self.config, 'use_rasa_nlu') else False

        logger.info("JARVIS initialized successfully")
        logger.info(f"  - Registered tools: {len(self.tool_registry.list_tools())}")
        logger.info(f"  - Permission level: {self.security.permission_level.name}")
        logger.info(f"  - Memory buffer: {self.config.conversation_buffer_size}")

    def _setup_logging(self):
        """Setup logging configuration."""
        # Create file handler with UTF-8 encoding
        file_handler = logging.FileHandler(self.config.log_file, encoding='utf-8')

        # Create stream handler with UTF-8 encoding
        stream_handler = logging.StreamHandler(sys.stdout)
        # Force UTF-8 for Windows console
        if hasattr(sys.stdout, 'reconfigure'):
            try:
                sys.stdout.reconfigure(encoding='utf-8')
            except (AttributeError, OSError, ValueError):
                pass  # Fallback if reconfigure fails (e.g., non-TTY, permission denied)

        # Set formatter
        formatter = logging.Formatter('%(asctime)s | %(levelname)s | %(name)s | %(message)s')
        file_handler.setFormatter(formatter)
        stream_handler.setFormatter(formatter)

        # Configure logging
        logging.basicConfig(
            level=getattr(logging, self.config.log_level),
            handlers=[file_handler, stream_handler]
        )

    def _register_builtin_tools(self):
        """Register all built-in tools.

        Two-phase registration:
        1. Register FindDirectoryTool first
        2. Register tools that depend on it (OpenDirectoryTool, OpenClaudeCodeTool)
        """
        # Phase 1: Register independent tools + FindDirectoryTool
        phase1_tools = [
            # File operations
            ReadFileTool(),
            ListDirectoryTool(),
            GetFileInfoTool(),
            FindDirectoryTool(),  # Must be first so others can use it
            OpenFileTool(),  # Open files with default application

            # System operations (optional — require psutil)
            *([] if SystemInfoTool is None else [SystemInfoTool()]),
            *([] if ProcessListTool is None else [ProcessListTool()]),
            *([] if GetProcessInfoTool is None else [GetProcessInfoTool()]),

            # Application control
            OpenApplicationTool(),
            CloseApplicationTool(),
            SmartLauncherTool(),  # Intelligent launcher for apps/web/files

            # Pattern Learning
            PatternLearningTool(pattern_learner=self.pattern_learner),

            # Clipboard operations
            ClipboardTool(),

            # Git operations
            GitCommitTool(),
            GitStatusTool(),
            GitUpdateTool(),

            # Search operations
            SearchFilesTool(security_manager=self.security),
            SearchContentTool(security_manager=self.security),
            HybridSearchTool(security_manager=self.security),

            # RAG operations (Phase 1.2)
            IngestDocumentTool(rag_pipeline=self._rag_pipeline),
            SearchRAGTool(rag_pipeline=self._rag_pipeline),
            ListRAGDocsTool(rag_pipeline=self._rag_pipeline),
            DeleteRAGDocTool(rag_pipeline=self._rag_pipeline),
            RAGStatsTool(rag_pipeline=self._rag_pipeline),

            # Media operations
            YouTubeSubtitleTool(),

            # Communication operations
            GmailAutoTool(),

            # Data management operations
            DriveBulkDownloadTool(),
        ]

        for tool in phase1_tools:
            self.tool_registry.register_tool(tool.to_tool())

        # Phase 2: Register tools that need tool_registry for dynamic search
        phase2_tools = [
            OpenDirectoryTool(tool_registry=self.tool_registry),
            OpenClaudeCodeTool(tool_registry=self.tool_registry),
            OpenConsoleTool(tool_registry=self.tool_registry),
        ]

        for tool in phase2_tools:
            self.tool_registry.register_tool(tool.to_tool())

        total_tools = len(phase1_tools) + len(phase2_tools)
        logger.info(f"Registered {total_tools} built-in tools")

    def _init_voice_input(self):
        """Lazy init voice input."""
        if self.voice_input is None:
            # Always use Whisper backend with the configured model
            self.voice_input = VoiceInput(
                backend=STTBackend.WHISPER,
                model=self.config.stt_model,  # Use model from config (small, base, etc.)
                language=self.config.stt_language,
                device=self.config.stt_device,
                bilingual=True  # Enable ES+EN bilingual support
            )

            if self.config.wake_word_enabled:
                self.wake_word_detector = WakeWordDetector(
                    wake_words=[self.config.wake_word],
                    threshold=self.config.wake_word_threshold
                )

            logger.info(f"Voice input initialized: Whisper ({self.config.stt_model})")

    def _init_voice_output(self):
        """Lazy init voice output."""
        if self.voice_output is None:
            # Map config to backend
            backend_map = {
                'pyttsx3': TTSBackend.PYTTSX3,
                'gtts': TTSBackend.GTTS,
                'elevenlabs': TTSBackend.ELEVENLABS,
                'windows': TTSBackend.WINDOWS_SAPI
            }
            backend = backend_map.get(self.config.tts_engine.lower(), TTSBackend.PYTTSX3)

            self.voice_output = VoiceOutput(
                backend=backend,
                voice=self.config.tts_voice,
                rate=self.config.tts_rate
            )

            logger.info(f"Voice output initialized: {backend.name}")

    async def _init_rasa(self):
        """Lazy init Rasa NLU."""
        if self.rasa_adapter is None and self.use_rasa:
            try:
                from .rasa_integration import get_rasa_adapter
                self.rasa_adapter = get_rasa_adapter()
                success = await self.rasa_adapter.initialize()
                if success:
                    logger.info("Rasa NLU initialized successfully")
                else:
                    logger.warning("Rasa NLU failed to initialize. Using fallback regex parsing.")
                    self.use_rasa = False
            except ImportError:
                logger.warning("Rasa not available. Install with: pip install rasa")
                self.use_rasa = False
            except (RuntimeError, ConnectionError, OSError) as e:
                logger.error(f"Rasa initialization error: {e}")
                self.use_rasa = False

    @property
    def rag_pipeline(self):
        """Lazy-load RAG pipeline (public property)."""
        return self._rag_pipeline

    def _init_rag(self):
        """Lazy init RAG pipeline."""
        if self._rag_pipeline is None and self.config.rag_enabled:
            if not RAG_AVAILABLE:
                logger.warning("RAG requested but rag_pipeline not available")
                return

            self._rag_pipeline = RAGPipeline(
                llm_provider=self.config.llm_provider,
                llm_model=self.config.llm_model,
                api_key=self.config.openai_api_key or self.config.anthropic_api_key or None,
                security_manager=self.security
            )

            logger.info(f"RAG initialized: {self.config.llm_provider}/{self.config.llm_model}")

    def process_query(
        self,
        query: str,
        use_voice: bool = False,
        add_to_memory: bool = True
    ) -> dict[str, Any]:
        """Process user query through full pipeline.

        Args:
            query: User query text
            use_voice: Speak response via TTS
            add_to_memory: Add to conversation memory

        Returns:
            Response dict with:
                - success (bool): Operation success
                - answer (str): Response text
                - intent (dict): Detected intent
                - metadata (dict): Additional info
        """
        logger.info(f"Processing query: {query}")

        # Save original query
        original_query = query

        # Add ORIGINAL query to memory (for learning purposes)
        if add_to_memory:
            self.memory.add_message("user", original_query)

        # FIRST: Check if this is a compound command (don't apply pattern learning to compound commands)
        preliminary_intent = self._detect_intent(query)

        if preliminary_intent['type'] == 'compound_command':
            # For compound commands, use original query as-is
            intent = preliminary_intent
            logger.info(f"Detected compound command, skipping pattern learning")
        else:
            # PRE-PROCESS: Pattern learning (aliases, normalization, typos)
            processed_query = self.pattern_learner.process_query(query)

            if processed_query != original_query:
                logger.info(f"📝 Pattern learning: '{original_query}' → '{processed_query}'")
                query = processed_query  # Use processed query for intent detection

            # Re-detect intent with processed query
            intent = self._detect_intent(query)

        logger.info(f"Detected intent: {intent['type']}")

        # Route to appropriate handler
        try:
            if intent['type'] == 'compound_command':
                response = self._handle_compound_command(intent, original_query)
            elif intent['type'] == 'tool_execution':
                response = self._handle_tool_execution(intent)
            elif intent['type'] == 'interactive_tool':
                response = self._handle_interactive_tool(intent)
            elif intent['type'] == 'search':
                response = self._handle_search(intent)
            elif intent['type'] == 'directory_path_query':
                response = self._handle_directory_path_query(intent)
            elif intent['type'] == 'question':
                response = self._handle_question(query)
            else:
                response = {
                    "success": False,
                    "answer": "No entendí tu solicitud. ¿Puedes reformularla?",
                    "intent": intent
                }
        except Exception as e:
            logger.error(f"Error processing query: {e}", exc_info=True)
            response = {
                "success": False,
                "answer": f"Error procesando solicitud: {str(e)}",
                "intent": intent,
                "error": str(e)
            }

        # Add response to memory
        if add_to_memory:
            answer = response.get("answer", "Error procesando solicitud")
            self.memory.add_message("assistant", answer, metadata=response)

        # Speak if requested
        if use_voice and self.config.tts_enabled:
            self._init_voice_output()
            self.voice_output.speak(response['answer'], block=False)

        return response

    async def _detect_intent_with_rasa(self, query: str) -> dict[str, Any] | None:
        """Try to detect intent using Rasa NLU first.

        Args:
            query: User query

        Returns:
            Intent dict if Rasa succeeds with high confidence, None otherwise
        """
        if not self.use_rasa:
            return None

        # Initialize Rasa if not done
        if self.rasa_adapter is None:
            await self._init_rasa()

        if self.rasa_adapter is None:
            return None

        try:
            # Parse with Rasa
            rasa_result = await self.rasa_adapter.parse_query(query)

            if not rasa_result:
                logger.debug("Rasa returned no result, using fallback")
                return None

            # Map Rasa result to JARVIS intent
            jarvis_intent = self.rasa_adapter.map_to_jarvis_intent(rasa_result)

            if jarvis_intent:
                logger.info(f"✨ Rasa NLU detected: {rasa_result['intent']} (confidence: {rasa_result['confidence']:.2f})")
                # Add entities to params
                jarvis_intent['params']['rasa_entities'] = rasa_result.get('entities', {})
                jarvis_intent['params']['confidence'] = rasa_result.get('confidence', 0.0)
                return jarvis_intent

            return None

        except (RuntimeError, asyncio.TimeoutError, ConnectionError) as e:
            logger.error(f"Rasa detection error: {e}")
            return None

    def _detect_intent(self, query: str) -> dict[str, Any]:
        """Detect user intent from query.

        Uses hybrid approach:
        1. Try Rasa NLU first (ML-based, high accuracy)
        2. Fallback to regex-based parsing (fast, deterministic)

        Args:
            query: User query

        Returns:
            Intent dict: {"type": str, "params": dict}
        """
        # Try Rasa first if enabled
        if self.use_rasa:
            try:
                rasa_intent = asyncio.run(self._detect_intent_with_rasa(query))
                if rasa_intent:
                    return rasa_intent
            except (RuntimeError, asyncio.TimeoutError, asyncio.CancelledError) as e:
                logger.debug(f"Rasa async error, using fallback: {e}")

        # Fallback to regex-based detection
        return self._detect_intent_regex(query)

    def _detect_intent_regex(self, query: str) -> dict[str, Any]:
        """Regex-based intent detection (fallback).

        Args:
            query: User query

        Returns:
            Intent dict: {"type": str, "params": dict}
        """
        query_lower = query.lower()

        # Define keyword lists upfront (used by multiple sections)
        search_keywords = ["busca", "search", "encuentra", "find", "grep"]
        file_keywords = ["lee", "read", "lista", "list", "archivos", "archivo", "file"]
        system_keywords = ["sistema", "system", "cpu", "memoria", "memory", "disco", "disk", "procesos", "processes", "proceso"]
        open_keywords = ["abre", "abrir", "open", "muestra", "mostrar", "lanza", "launch"]
        close_keywords = ["cierra", "close", "termina"]

        # SEARCH ON SERVICE: Detect "busca X en Y" pattern (e.g., "busca aitana en youtube")
        # Pattern: search_keyword + content + "en/in" + service

        # Check for "busca X en Y" or "search X on/in Y"
        # Use word boundaries around "en"/"in"/"on" to avoid matching inside words
        search_on_service_pattern = r'\b(busca|search|encuentra|find)\s+(.+?)\s+\b(en|in|on)\b\s+(youtube|google|bing|netflix|github|spotify)\b'
        match = re.search(search_on_service_pattern, query_lower, re.IGNORECASE)

        if match:
            search_verb = match.group(1)
            search_content = match.group(2).strip()
            preposition = match.group(3)
            service = match.group(4).strip()

            logger.info(f"Detected search-on-service pattern: verb='{search_verb}', content='{search_content}', service='{service}'")
            logger.debug(f"Search-on-service: '{search_content}' on '{service}'")

            # Convert to compound command format that smart_launcher understands
            # This will be handled as "abre youtube y busca aitana"
            return {
                "type": "compound_command",
                "params": {
                    "commands": [f"abre {service}", f"busca {search_content}"],
                    "primary_verb": "abre"
                }
            }

        # COMPOUND COMMANDS: Detect multiple commands separated by "y"/"i" (and)
        # Examples: "abre youtube y netflix", "abre youtube i facebook"
        # Split pattern: " y " or " i " with action verb context

        # Check if query contains " y " or " i " with action verbs on both sides
        if ' y ' in query_lower or ' i ' in query_lower:
            # Split by " y " or " i " and check if we have valid action verbs
            parts = re.split(r'\s+[yi]\s+', query, flags=re.IGNORECASE)

            if len(parts) >= 2:
                # Check if first part has an action verb
                first_has_verb = any(kw in parts[0].lower() for kw in open_keywords + search_keywords + close_keywords)

                # Check if second part has an action verb OR is preceded by an action verb in first part
                second_has_verb = any(kw in parts[1].lower() for kw in open_keywords + search_keywords + close_keywords)

                # If first part has verb and second doesn't, it might be a compound like "abre youtube y busca aitana"
                # We need to inherit the action verb
                if first_has_verb and len(parts) >= 2:
                    # Extract primary verb from first part
                    primary_verb = None
                    for verb in open_keywords + search_keywords:
                        if verb in parts[0].lower():
                            primary_verb = verb
                            break

                    # Process as compound command
                    return {
                        "type": "compound_command",
                        "params": {
                            "commands": [part.strip() for part in parts],
                            "primary_verb": primary_verb
                        }
                    }

        # CLIPBOARD: Check if this is a clipboard operation
        clipboard_keywords = ['clipboard', 'portapapeles', 'portapapel', 'copiar', 'pegar', 'copy', 'paste']
        if any(ck in query_lower for ck in clipboard_keywords):
            # Detect specific clipboard action
            if any(w in query_lower for w in ['copia', 'copiar', 'copy']):
                # Extract text to copy (everything after "copy"/"copiar")
                for keyword in ['copia', 'copiar', 'copy']:
                    if keyword in query_lower:
                        idx = query_lower.find(keyword) + len(keyword)
                        text_to_copy = query[idx:].strip()
                        if text_to_copy:
                            return {
                                "type": "tool_execution",
                                "params": {
                                    "tool": "clipboard",
                                    "action": "copy",
                                    "text": text_to_copy
                                }
                            }
                        break

            if any(w in query_lower for w in ['pega', 'pegar', 'paste']):
                return {
                    "type": "tool_execution",
                    "params": {
                        "tool": "clipboard",
                        "action": "paste"
                    }
                }

            if any(w in query_lower for w in ['historial', 'history']):
                return {
                    "type": "tool_execution",
                    "params": {
                        "tool": "clipboard",
                        "action": "history"
                    }
                }

            if any(w in query_lower for w in ['busca', 'search', 'encuentra']):
                # Extract search query
                for keyword in ['busca', 'search', 'encuentra']:
                    if keyword in query_lower:
                        idx = query_lower.find(keyword) + len(keyword)
                        search_query = query[idx:].strip().replace('en clipboard', '').replace('in clipboard', '').strip()
                        if search_query:
                            return {
                                "type": "tool_execution",
                                "params": {
                                    "tool": "clipboard",
                                    "action": "search",
                                    "query": search_query
                                }
                            }
                        break

            if any(w in query_lower for w in ['limpia', 'limpiar', 'clear', 'borra', 'borrar']):
                return {
                    "type": "tool_execution",
                    "params": {
                        "tool": "clipboard",
                        "action": "clear"
                    }
                }

            if any(w in query_lower for w in ['observa', 'monitor', 'watch', 'vigila']):
                return {
                    "type": "tool_execution",
                    "params": {
                        "tool": "clipboard",
                        "action": "watch",
                        "enable": True
                    }
                }

            if any(w in query_lower for w in ['estadisticas', 'stats', 'info']):
                return {
                    "type": "tool_execution",
                    "params": {
                        "tool": "clipboard",
                        "action": "stats"
                    }
                }

        # GOOGLE DRIVE/PHOTOS: Check if this is a Google Drive/Photos download request (HIGH PRIORITY)
        drive_keywords = ['drive', 'google drive', 'gdrive', 'google fotos', 'google photos', 'fotos de google', 'photos']
        download_keywords = ['descarga', 'descargar', 'download', 'bajame', 'bajar']

        # Match pattern 1: Explicit "drive" or "google photos" + "descarga"
        explicit_match = any(dk in query_lower for dk in drive_keywords) and any(dlk in query_lower for dlk in download_keywords)

        # Match pattern 2: "descarga" + "fotos/imagenes" (implicit Google Photos)
        implicit_match = (
            any(dlk in query_lower for dlk in download_keywords) and
            any(word in query_lower for word in ['foto', 'fotos', 'imagen', 'imagenes', 'photo', 'pictures']) and
            any(w in query_lower for w in ['google', 'todas', 'all', 'mis'])  # Context clues
        )

        if explicit_match or implicit_match:
            # Detect file type to download
            file_type = "images"  # Default

            if any(word in query_lower for word in ['foto', 'fotos', 'imagen', 'imagenes', 'photo', 'photos', 'picture', 'pictures']):
                file_type = "images"
            elif any(word in query_lower for word in ['documento', 'documentos', 'document', 'documents', 'pdf', 'doc']):
                file_type = "documents"
            elif any(word in query_lower for word in ['todo', 'all', 'everything']):
                file_type = "all"

            # Detect compression format
            compression_format = "zip"  # Default
            if 'rar' in query_lower:
                compression_format = "rar"
            elif 'zip' in query_lower:
                compression_format = "zip"

            return {
                "type": "tool_execution",
                "params": {
                    "tool": "drive_bulk_download",
                    "file_type": file_type,
                    "compression_format": compression_format
                }
            }

        # GMAIL: Check if this is an email-related query (HIGH PRIORITY - before smart_launch)
        email_keywords = [
            'mail', 'email', 'correo', 'mensaje',
            'inbox', 'bandeja', 'enviado', 'sent',
            'no leido', 'sin leer', 'unread'
        ]
        email_actions = {
            'list': ['lista', 'muestra', 'ver', 'tengo', 'hay', 'list', 'show'],
            'search': ['busca', 'encuentra', 'search', 'find', 'de ', 'from '],
            'read': ['lee', 'leer', 'read', 'abre', 'open'],
            'send': ['envia', 'enviar', 'send', 'escribe', 'write'],
            'delete': ['borra', 'borrar', 'delete', 'elimina', 'eliminar', 'remove']
        }

        # EXCEPTION: If query is just "abre gmail" or "open gmail", let smart_launcher handle it
        # This allows opening the Gmail webpage instead of triggering email tool
        simple_gmail_open = query_lower.strip() in ['abre gmail', 'open gmail', 'gmail']

        # Check if query mentions emails (but exclude simple gmail open)
        if not simple_gmail_open and any(kw in query_lower for kw in email_keywords):
            # Determine operation
            operation = "list"  # Default

            if any(kw in query_lower for kw in email_actions['delete']):
                operation = "delete"
            elif any(kw in query_lower for kw in email_actions['search']):
                operation = "search"
            elif any(kw in query_lower for kw in email_actions['send']):
                operation = "send"
            elif any(kw in query_lower for kw in email_actions['read']):
                operation = "read"

            return {
                "type": "tool_execution",
                "params": {
                    "tool": "gmail",
                    "operation": operation,
                    "query": query  # Pass full query for parameter extraction
                }
            }

        # Check if this is a follow-up query first
        followup_entity = self.context_manager.get_followup_entity(query)
        if followup_entity:
            logger.info(f"Detected follow-up query about entity: {followup_entity.name}")

            # Handle based on entity type and query intent
            if "abre" in query_lower or "open" in query_lower or "muestra" in query_lower:
                # User wants to open the entity they just asked about
                if followup_entity.entity_type == "directory":
                    return {
                        "type": "tool_execution",
                        "params": {
                            "tool": "open_directory",
                            "query": followup_entity.name,
                            "context_entity": followup_entity.name
                        }
                    }
                elif followup_entity.entity_type in ["application", "website"]:
                    return {
                        "type": "tool_execution",
                        "params": {
                            "tool": "smart_launch",
                            "query": followup_entity.name,
                            "context_entity": followup_entity.name
                        }
                    }

        # Git operations (check FIRST - high priority)
        # Support multiple ways of requesting git commit:
        # - "hazme un commit"
        # - "haz un git de rag"
        # - "commit de esto"
        # - "git de X"
        git_commit_keywords = [
            "commit", "hazme un commit", "hacer commit", "crea un commit",
            "git commit", "haz un git", "hacer git", "git de"
        ]
        if any(gk in query_lower for gk in git_commit_keywords):
            return {
                "type": "interactive_tool",
                "params": {
                    "tool": "git_commit",
                    "query": query
                }
            }

        # Git status
        if "git status" in query_lower or "estado del repo" in query_lower or "estado git" in query_lower:
            return {
                "type": "tool_execution",
                "params": {
                    "tool": "git_status",
                    "query": query
                }
            }

        # Git update (pull/push/fetch)
        # IMPORTANT: Only detect Git commands when there's EXPLICIT git context
        # Do NOT assume directory names are git commands
        has_git = any(word in query_lower for word in ["git", "repo", "repos", "repositorio"])
        has_update = any(word in query_lower for word in ["actualizar", "actualiza", "update", "pull", "push", "fetch", "sync", "actualiz"])  # Added partial match

        # Also detect "actualiza X" where X might be a repo name
        # Check if query starts with update word (before checking has_git)
        update_starters = ["actualiza ", "actualizar ", "actualiz", "update ", "pull ", "push ", "fetch ", "sync "]
        if any(query_lower.startswith(starter) for starter in update_starters):
            has_update = True
            # Assume it's a git operation if it starts with update verb
            has_git = True

        # REMOVED: Dangerous heuristic that assumed single-word directory names were git commands
        # Old logic: "If you say 'proyectos' alone, assume git update" - TOO AGGRESSIVE
        # New logic: ONLY detect git if explicit git keywords present

        if has_git and has_update:
            return {
                "type": "tool_execution",
                "params": {
                    "tool": "git_update",
                    "query": query
                }
            }

        # Claude Code opening (check FIRST - high priority)
        # Matches: "claude code", "abre claude code", "claude-code", "claude" alone

        # Check for Claude Code patterns
        claude_code_patterns = [
            r'\bclaude[\s-]code\b',  # "claude code" or "claude-code"
            r'\bclaudecode\b',        # "claudecode"
        ]

        # Also check for standalone "claude" (common after normalization removes "abre")
        # But exclude if it's asking about Claude AI (chatbot)
        standalone_claude = r'\bclaude\b'
        is_claude_code_query = any(re.search(p, query_lower) for p in claude_code_patterns)
        is_standalone_claude = re.search(standalone_claude, query_lower) is not None

        # Exclude patterns that suggest user wants Claude AI (chatbot), not CLI
        exclude_ai_patterns = [
            r'\bpregunta\b', r'\bchat\b', r'\bconversa\b', r'\bhabla\b',
            r'\bresponde\b', r'\bdime\b', r'\bexplica\b', r'\bconsulta\b'
        ]
        is_ai_query = any(re.search(p, query_lower) for p in exclude_ai_patterns)

        if (is_claude_code_query or (is_standalone_claude and not is_ai_query)):
            # Check if it's explicitly asking to CLOSE
            close_keywords = ["cierra", "close", "termina", "mata", "kill"]
            if not any(ckw in query_lower for ckw in close_keywords):
                return {
                    "type": "tool_execution",
                    "params": {
                        "tool": "open_claude_code",
                        "query": query
                    }
                }

        # Application control vs Directory opening
        # Strategy: Check if it's a known application first, otherwise treat as directory
        # REMOVED: app_keywords list - now handled by SmartLauncher for better detection
        # Keywords already defined at top of function

        has_open = any(ok in query_lower for ok in open_keywords)
        has_close = any(ck in query_lower for ck in close_keywords)
        # REMOVED: has_known_app check - SmartLauncher will handle app detection

        # Explicit directory keywords take precedence
        dir_keywords = ["directorio", "carpeta", "folder", "directory", "explorador", "explorer"]
        has_dir_keyword = any(dk in query_lower for dk in dir_keywords)

        # File detection (check for file extensions)
        file_extensions = ['.md', '.pdf', '.txt', '.docx', '.xlsx', '.pptx', '.jpg', '.png',
                          '.json', '.xml', '.csv', '.py', '.js', '.html', '.css']
        has_file_extension = any(ext in query_lower for ext in file_extensions)

        # Check if query contains a filename-like pattern
        words = query.split()
        for word in words:
            # Remove common words
            if word.lower() in open_keywords + dir_keywords:
                continue
            # Check if it looks like a filename (has extension or contains .)
            if '.' in word and not word.startswith('.'):
                has_file_extension = True
                break

        if has_file_extension and has_open:
            # File open request
            return {
                "type": "tool_execution",
                "params": {
                    "tool": "open_file",
                    "query": query
                }
            }

        if has_dir_keyword and has_open:
            # Explicit directory request
            return {
                "type": "tool_execution",
                "params": {
                    "tool": "open_directory",
                    "query": query
                }
            }

        # Check for URL opening pattern: "abre X en Y" where Y is a browser
        # Pattern: "abre netflix en chrome", "open youtube in brave"
        url_separator = None
        if " en " in query_lower:
            url_separator = " en "
        elif " in " in query_lower:
            url_separator = " in "

        if has_open and url_separator:
            # Extract browser and site
            parts = query_lower.split(url_separator, 1)
            if len(parts) == 2:
                potential_browser = parts[1].strip()
                # Check if the part after separator is a known browser
                browsers = ["brave", "chrome", "firefox", "edge"]
                if any(browser in potential_browser for browser in browsers):
                    # This is a "abre X en/in browser" pattern - use SmartLauncher
                    return {
                        "type": "tool_execution",
                        "params": {
                            "tool": "smart_launch",
                            "query": query
                        }
                    }

        # REMOVED: has_known_app blocks - SmartLauncher handles all app opening now
        # Close application is handled separately
        if has_close:
            # Extract app identifier from query
            return {
                "type": "tool_execution",
                "params": {
                    "tool": "close_application",
                    "query": query
                }
            }

        # Smart Launcher - Detect simple commands like "netflix", "youtube", "pdf X"
        # OPTIMIZED: Check for common web services, apps, or file requests WITHOUT "abre"
        # NOTE: 'claude' is NOT in this list because 'claude code' is handled separately
        smart_launch_triggers = [
            'netflix', 'youtube', 'gmail', 'github', 'spotify',
            'chatgpt', 'twitter', 'instagram', 'reddit',
            'pdf', 'documento', 'doc', 'archivo',
            # Common directories (now SmartLauncher handles them intelligently)
            'proyectos', 'rag', 'gym', 'desktop', 'downloads', 'documents',
            # Browsers and common apps
            'brave', 'chrome', 'firefox', 'edge', 'navegador'
        ]

        # Check if query is a simple command (no "abre" needed)
        # IMPROVED: More permissive - allow single word commands or short phrases
        is_simple_command = (
            len(query.split()) <= 6 and  # Short query (increased from 4 to 6)
            not has_dir_keyword and  # Not explicitly asking for directory
            not any(kw in query_lower for kw in search_keywords) and  # Not a search
            not any(kw in query_lower for kw in file_keywords) and  # Not a file operation
            not any(kw in query_lower for kw in system_keywords) and  # Not system info
            not has_close  # Not closing anything
        )

        # Also catch "abre X" for web/apps (not directories)
        is_smart_open = (
            has_open and
            not has_dir_keyword
        )

        # NEW: Detect if query is JUST a single word that could be an app/web/directory
        # Examples: "brave", "proyectos", "netflix", "rag"
        is_single_entity = (
            len(query.split()) == 1 and
            not has_close and
            not any(kw in query_lower for kw in search_keywords + file_keywords + system_keywords)
        )

        if is_simple_command or is_smart_open or is_single_entity:
            return {
                "type": "tool_execution",
                "params": {
                    "tool": "smart_launch",
                    "query": query
                }
            }

        # REMOVED: Redundant "abre X" handling - now handled by is_smart_open above

        # File operations
        # Keywords already defined at top of function
        if any(kw in query_lower for kw in file_keywords):
            # Determine specific tool
            if "lee" in query_lower or "read" in query_lower:
                return {
                    "type": "tool_execution",
                    "params": {
                        "tool": "read_file",
                        "query": query
                    }
                }
            elif "lista" in query_lower or "list" in query_lower:
                return {
                    "type": "tool_execution",
                    "params": {
                        "tool": "list_directory",
                        "query": query
                    }
                }
            else:
                return {
                    "type": "tool_execution",
                    "params": {
                        "tool": "get_file_info",
                        "query": query
                    }
                }

        # System info
        # Keywords already defined at top of function
        if any(kw in query_lower for kw in system_keywords):
            if "proceso" in query_lower or "process" in query_lower:
                return {
                    "type": "tool_execution",
                    "params": {
                        "tool": "list_processes",
                        "query": query
                    }
                }
            else:
                return {
                    "type": "tool_execution",
                    "params": {
                        "tool": "system_info",
                        "query": query
                    }
                }

        # RAG operations (Phase 1.2)
        rag_keywords = ["rag", "índice", "index", "indexa", "ingiere", "ingest", "documenta"]
        if any(kw in query_lower for kw in rag_keywords):
            # Ingest document
            if "ingiere" in query_lower or "ingest" in query_lower or "indexa" in query_lower or "añade" in query_lower or "anadir" in query_lower:
                return {
                    "type": "tool_execution",
                    "params": {
                        "tool": "ingest_document",
                        "query": query
                    }
                }
            # Delete document
            elif "elimina" in query_lower or "borra" in query_lower or "delete" in query_lower:
                return {
                    "type": "tool_execution",
                    "params": {
                        "tool": "delete_rag_doc",
                        "query": query
                    }
                }
            # List documents
            elif "lista" in query_lower or "muestra" in query_lower or "list" in query_lower or "qué documentos" in query_lower or "que documentos" in query_lower:
                return {
                    "type": "tool_execution",
                    "params": {
                        "tool": "list_rag_docs",
                        "query": query
                    }
                }
            # RAG stats
            elif "estadísticas" in query_lower or "estadisticas" in query_lower or "stats" in query_lower or "cuántos" in query_lower or "cuantos" in query_lower:
                return {
                    "type": "tool_execution",
                    "params": {
                        "tool": "rag_stats",
                        "query": query
                    }
                }
            # Search RAG (only if explicitly searching in RAG context)
            elif ("busca" in query_lower or "search" in query_lower or "encuentra" in query_lower):
                # Only trigger RAG search if query explicitly mentions RAG/documents
                # Otherwise, let it fall through to web search
                if any(ctx in query_lower for ctx in ["en rag", "en documentos", "en docs", "en el índice", "en el indice", "in rag", "in documents", "in docs", "in index"]):
                    return {
                        "type": "tool_execution",
                        "params": {
                            "tool": "search_rag",
                            "query": query
                        }
                    }

        # WEB SEARCH: Default behavior for "busca X" (unless it's RAG, filesystem, or other specific context)
        # Priority: Google search > Filesystem search > RAG search
        if any(kw in query_lower for kw in search_keywords):
            # Check context to determine search type
            is_filesystem_search = any(ctx in query_lower for ctx in ["archivo", "archivos", "file", "files", "carpeta", "folder", "en disco", "on disk"])
            is_rag_search = any(ctx in query_lower for ctx in ["rag", "documento", "documentos", "document", "documents", "índice", "indice", "index"])

            # Default to Google search for simple "busca X"
            if not is_filesystem_search and not is_rag_search:
                # Extract search query
                search_query = query

                # Remove search keywords (busca, search, etc.)
                for kw in search_keywords:
                    search_query = re.sub(r'\b' + kw + r'\b', '', search_query, flags=re.IGNORECASE).strip()

                # Remove "en google" / "in google" if present
                search_query = re.sub(r'\ben\s+google\b', '', search_query, flags=re.IGNORECASE).strip()
                search_query = re.sub(r'\bin\s+google\b', '', search_query, flags=re.IGNORECASE).strip()

                if search_query:
                    # Use smart_launch with Google search
                    logger.info(f"Detected web search: '{search_query}'")
                    return {
                        "type": "tool_execution",
                        "params": {
                            "tool": "smart_launch",
                            "query": "google",
                            "search_query": search_query
                        }
                    }

            # Filesystem search
            elif is_filesystem_search:
                return {
                    "type": "search",
                    "params": {"query": query}
                }

        # Directory path queries (WHERE is X directory/folder?)
        # More flexible - detects "donde esta X", "ubicacion de X", "ruta de X", etc.
        location_keywords = ["dónde", "donde", "where", "ubicación", "ubicacion", "location", "ruta", "path"]
        folder_keywords = ["carpeta", "directorio", "folder", "directory", "proyecto"]

        has_location_query = any(kw in query_lower for kw in location_keywords)
        has_folder_mention = any(kw in query_lower for kw in folder_keywords)

        # Also check for follow-up queries like "dame el directorio exacto"
        is_followup_query = any(phrase in query_lower for phrase in [
            "directorio exacto",
            "ruta exacta",
            "exact path",
            "dame el directorio",
            "dame la ruta"
        ])

        if has_location_query or is_followup_query:
            # If has location keyword OR is explicit path request
            return {
                "type": "directory_path_query",
                "params": {"query": query}
            }

        # Default: question (RAG)
        return {
            "type": "question",
            "params": {"query": query}
        }

    def _handle_compound_command(self, intent: dict[str, Any], original_query: str) -> dict[str, Any]:
        """Handle compound commands (e.g., 'abre youtube y busca aitana').

        Args:
            intent: Intent dict with compound command info
            original_query: Original user query

        Returns:
            Response dict with results from all sub-commands
        """
        logger.debug("_handle_compound_command: Starting...")
        commands = intent['params']['commands']
        primary_verb = intent['params'].get('primary_verb')

        logger.info(f"Processing compound command: {len(commands)} sub-commands")
        logger.info(f"Commands: {commands}")
        logger.info(f"Primary verb: {primary_verb}")
        logger.debug(f"Commands: {commands}, Primary verb: {primary_verb}")

        # Validate compound command makes sense
        # 1. Not too many parts (>2 is suspicious unless they're simple)
        # 2. Parts should be coherent (not random words)
        if len(commands) >= 3:
            # Check if commands have conflicting actions (open, close, search all together)
            has_open = any(any(kw in cmd.lower() for kw in ["abre", "abrir", "open"]) for cmd in commands)
            has_close = any(any(kw in cmd.lower() for kw in ["cierra", "close"]) for cmd in commands)
            has_search = any(any(kw in cmd.lower() for kw in ["busca", "search"]) for cmd in commands)

            # If has conflicting verbs, likely nonsensical
            conflicting_count = sum([has_open, has_close, has_search])
            if conflicting_count >= 3:
                logger.warning(f"Compound command has conflicting actions (open, close, search)")
                return {
                    "success": False,
                    "answer": "No entiendo. Estás pidiendo abrir, cerrar y buscar al mismo tiempo. ¿Qué quieres hacer?",
                    "intent": intent,
                    "metadata": {
                        "invalid_compound": True
                    }
                }

        results = []
        answers = []

        # SPECIAL CASE: "abre X y busca Y" → Open X with search for Y
        # Also handles: "busca Y y abre X" (inverted order)
        # Excludes: "busca en google" (explicit google search)
        logger.debug(f"Checking if len(commands) == 2: {len(commands) == 2}")
        if len(commands) == 2:
            cmd1_lower = commands[0].lower()
            cmd2_lower = commands[1].lower()

            # Detect "open/abre" and "search/busca" commands
            has_open_cmd1 = any(kw in cmd1_lower for kw in ["abre", "abrir", "open"])
            has_search_cmd1 = any(kw in cmd2_lower for kw in ["busca", "buscar", "search"])

            has_open_cmd2 = any(kw in cmd2_lower for kw in ["abre", "abrir", "open"])
            has_search_cmd2 = any(kw in cmd1_lower for kw in ["busca", "buscar", "search"])

            # Check if search has explicit "en google" / "in google"
            has_explicit_google_cmd1 = re.search(r'\ben\s+google\b', cmd1_lower) is not None
            has_explicit_google_cmd2 = re.search(r'\ben\s+google\b', cmd2_lower) is not None
            has_explicit_google = has_explicit_google_cmd1 or has_explicit_google_cmd2

            # Pattern 1: "abre X y busca Y" (without "en google")
            is_open_then_search = has_open_cmd1 and has_search_cmd1 and not has_explicit_google

            # Pattern 2: "busca Y y abre X" (without "en google")
            is_search_then_open = has_search_cmd2 and has_open_cmd2 and not has_explicit_google

            if is_open_then_search or is_search_then_open:
                logger.debug("Detected contextual open+search pattern")

                # Extract service and search query based on order
                if is_open_then_search:
                    # "abre youtube y busca aitana"
                    service_cmd = commands[0]
                    search_cmd = commands[1]
                else:
                    # "busca aitana y abre youtube"
                    service_cmd = commands[1]
                    search_cmd = commands[0]

                # Extract service name (remove "abre"/"open")
                service = service_cmd
                for kw in ["abre", "abrir", "open"]:
                    service = re.sub(r'\b' + kw + r'\b', '', service, flags=re.IGNORECASE).strip()

                # Extract search query (remove "busca"/"search")
                search_query = search_cmd
                for kw in ["busca", "buscar", "search"]:
                    search_query = re.sub(r'\b' + kw + r'\b', '', search_query, flags=re.IGNORECASE).strip()

                logger.info(f"Detected contextual search: service='{service}', search='{search_query}'")
                logger.debug(f"Service: '{service}', Search query: '{search_query}'")

                # Execute as single smart_launch with search_query
                logger.debug("Calling tool_registry.execute_tool('smart_launch', ...)")
                result = self.tool_registry.execute_tool(
                    "smart_launch",
                    query=service,
                    search_query=search_query,
                    persistent_memory=self.persistent_memory
                )
                logger.debug(f"execute_tool completed. Success: {result.success}")

                logger.debug("Calling _format_tool_response...")
                answer = self._format_tool_response("smart_launch", result)
                logger.debug(f"_format_tool_response completed. Answer: {answer[:100] if len(answer) > 100 else answer}")

                logger.debug("Returning response...")
                return {
                    "success": result.success,
                    "answer": answer,
                    "intent": intent,
                    "tool_result": result.to_dict(),
                    "metadata": {
                        "compound_command": True,
                        "optimized_as_contextual_search": True
                    }
                }

        # NORMAL COMPOUND: Execute each sub-command sequentially
        for i, cmd in enumerate(commands):
            # Process each sub-command
            # For the first command, use it as-is
            # For subsequent commands, prepend primary verb if not present
            if i > 0 and primary_verb and not any(kw in cmd.lower() for kw in ["abre", "busca", "cierra", "open", "search", "close"]):
                cmd = f"{primary_verb} {cmd}"

            logger.info(f"Sub-command {i+1}/{len(commands)}: '{cmd}'")

            # Detect intent for this sub-command
            sub_intent = self._detect_intent(cmd)

            # Execute the sub-command
            try:
                if sub_intent['type'] == 'tool_execution':
                    sub_response = self._handle_tool_execution(sub_intent)
                elif sub_intent['type'] == 'search':
                    sub_response = self._handle_search(sub_intent)
                else:
                    # Fallback to question handling
                    sub_response = self._handle_question(cmd)

                results.append(sub_response)
                answers.append(sub_response.get('answer', ''))

            except Exception as e:
                logger.error(f"Error processing sub-command '{cmd}': {e}")
                results.append({
                    "success": False,
                    "answer": f"Error: {str(e)}",
                    "error": str(e)
                })
                answers.append(f"Error en '{cmd}': {str(e)}")

        # Combine results
        all_success = all(r.get('success', False) for r in results)

        # Format final answer
        if all_success:
            final_answer = f"✅ Ejecuté {len(commands)} acciones:\n" + "\n".join(f"{i+1}. {ans}" for i, ans in enumerate(answers))
        else:
            final_answer = f"⚠️ Ejecuté {len(commands)} acciones (algunas fallaron):\n" + "\n".join(f"{i+1}. {ans}" for i, ans in enumerate(answers))

        return {
            "success": all_success,
            "answer": final_answer,
            "intent": intent,
            "sub_results": results,
            "metadata": {
                "compound_command": True,
                "num_commands": len(commands)
            }
        }

    def _handle_tool_execution(self, intent: dict[str, Any]) -> dict[str, Any]:
        """Handle tool execution requests.

        Args:
            intent: Intent dict with tool and params

        Returns:
            Response dict
        """
        tool_name = intent['params']['tool']
        query = intent['params'].get('query', '')  # Make query optional

        # Extract parameters from natural language query (simple heuristics)
        params = self._extract_tool_params(tool_name, query, intent)

        # Execute tool
        result = self.tool_registry.execute_tool(tool_name, **params)

        # CHECK: If tool requires user confirmation/choice, convert to interactive
        if result.metadata and result.metadata.get("requires_confirmation"):
            logger.info(f"Tool '{tool_name}' requires user confirmation, converting to interactive")

            # Extract question and options from result
            question = result.data.get("question", "¿Qué quieres hacer?")
            options = result.data.get("options", [])

            return {
                "success": True,  # Tool executed successfully, but needs user input
                "answer": f"{question}",
                "tool_result": result.to_dict(),
                "intent": intent,
                "requires_user_choice": True,
                "interactive_type": result.data.get("interactive_type", "generic"),
                "options": options,
                "proposed_data": result.data
            }

        if result.success:
            # Format response based on tool
            answer = self._format_tool_response(tool_name, result)
        else:
            answer = f"Error ejecutando herramienta '{tool_name}': {result.error}"

        return {
            "success": result.success,
            "answer": answer,
            "tool_result": result.to_dict(),
            "intent": intent
        }

    def _handle_interactive_tool(self, intent: dict[str, Any]) -> dict[str, Any]:
        """Handle interactive tool execution (git commit, etc).

        These tools present options to the user and wait for confirmation.

        Args:
            intent: Intent dict with tool and params

        Returns:
            Response dict with options for user
        """
        tool_name = intent['params']['tool']
        query = intent['params']['query']

        # Extract additional parameters from query
        tool_params = {"branch_option": "ask", "auto_message": True}

        # For git_commit, extract working directory if specified
        if tool_name == "git_commit":
            # Check for patterns like "git de rag", "commit de X"
            query_lower = query.lower()
            directory_to_commit = None

            # Pattern: "git de X" or "commit de X"
            if " de " in query_lower:
                parts = query_lower.split(" de ", 1)
                if len(parts) == 2:
                    directory_name = parts[1].strip()
                    # Try to resolve directory using find_directory
                    find_result = self.tool_registry.execute_tool("find_directory", directory_name=directory_name, max_results=1)
                    if find_result.success and find_result.data.get('matches'):
                        directory_to_commit = find_result.data['matches'][0]
                        logger.info(f"Resolved directory '{directory_name}' to: {directory_to_commit}")

            if directory_to_commit:
                tool_params['working_directory'] = directory_to_commit

        # Execute tool in preparation mode
        result = self.tool_registry.execute_tool(tool_name, **tool_params)

        if result.success:
            # Format response with options
            answer = self._format_tool_response(tool_name, result)

            return {
                "success": True,
                "answer": answer,
                "tool_result": result.to_dict(),
                "intent": intent,
                "requires_user_choice": True,
                "options": result.data.get('options', {}),
                "proposed_data": result.data
            }
        else:
            return {
                "success": False,
                "answer": f"Error preparando {tool_name}: {result.error}",
                "intent": intent
            }

    def _resolve_directory_alias(self, path: str) -> str:
        """Resolve directory alias using dynamic search.

        Args:
            path: Path or alias (e.g., "proyectos", "de proyectos", "C:\\Users\\...")

        Returns:
            Resolved path or original if no alias found
        """
        # If it's already a full path, return as-is
        if ':' in path or path.startswith('/') or path.startswith('\\') or path == '.':
            return path

        # Clean up common Spanish articles and prepositions
        clean_path = path.lower()
        for word in ["el ", "la ", "los ", "las ", "de ", "del ", "directorio ", "carpeta "]:
            clean_path = clean_path.replace(word, "")
        clean_path = clean_path.strip()

        # Try dynamic directory search first
        try:
            result = self.tool_registry.execute_tool(
                "find_directory",
                directory_name=clean_path,
                max_results=1,  # Only need first match
                search_depth=4
            )

            if result.success and result.data and result.data.get('matches'):
                found_path = result.data['matches'][0]
                logger.info(f"Resolved alias '{path}' → '{found_path}' (dynamic search)")
                return found_path
        except (FileNotFoundError, PermissionError, OSError, ValueError) as e:
            logger.debug(f"Dynamic search failed for '{path}': {e}")

        # Parse memory for custom directories (format: - Name: `path`)
        try:
            pattern = r'-\s*[^:]+:\s*`([^`]+)`'
            matches = re.findall(pattern, memory_content)

            for matched_path in matches:
                # Check if the alias appears in the line before the path
                # Simple heuristic: if clean_path is in the matched_path name or path
                if clean_path in matched_path.lower():
                    logger.info(f"Resolved from memory '{path}' → '{matched_path}'")
                    return matched_path

        except (re.error, AttributeError) as e:
            logger.error(f"Error parsing directory alias from memory: {e}")

        # Return original if no alias found
        return path

    def _extract_tool_params(self, tool_name: str, query: str, intent: dict[str, Any] = None) -> dict[str, Any]:
        """Extract tool parameters from natural language query.

        Args:
            tool_name: Tool to execute
            query: Natural language query
            intent: Intent dict (optional, for context access)

        Returns:
            Parameters dict
        """
        # START: Preserve existing parameters from intent
        params = {}
        if intent is None:
            intent = {}

        # If intent already has parameters (besides 'tool' and 'query'), preserve them
        existing_params = intent.get('params', {})
        for key, value in existing_params.items():
            if key not in ['tool', 'query']:  # Don't copy these meta params
                params[key] = value

        query_lower = query.lower()

        if tool_name == "read_file":
            # Extract filename (last word often)
            words = query.split()
            if words:
                params['path'] = words[-1]
            params['max_bytes'] = 2000  # Limit for display

        elif tool_name == "list_directory":
            # Extract path if mentioned
            if "en" in query_lower:
                words = query.split("en", 1)[1].strip().split()
                if words:
                    params['path'] = words[0]
            else:
                params['path'] = "."

            # Check for pattern
            if ".py" in query_lower:
                params['pattern'] = "*.py"
            elif ".txt" in query_lower:
                params['pattern'] = "*.txt"
            else:
                params['pattern'] = "*"

        elif tool_name == "system_info":
            # Determine detail level
            if "detallado" in query_lower or "detailed" in query_lower:
                params['detail_level'] = "detailed"
            elif "completo" in query_lower or "full" in query_lower:
                params['detail_level'] = "full"
            else:
                params['detail_level'] = "basic"

        elif tool_name == "list_processes":
            params['sort_by'] = "cpu"
            params['limit'] = 10

        # Application tools
        elif tool_name == "open_application":
            # Check if this is URL opening mode ("abre X en browser" or "open X in browser")
            url_separator = None
            if " en " in query_lower:
                url_separator = " en "
            elif " in " in query_lower:
                url_separator = " in "

            if url_separator:
                parts = query_lower.split(url_separator, 1)
                if len(parts) == 2:
                    site_part = parts[0]
                    browser_part = parts[1]

                    # Extract browser name
                    browsers = ["brave", "chrome", "firefox", "edge"]
                    browser_name = None
                    for browser in browsers:
                        if browser in browser_part:
                            browser_name = browser
                            break

                    # Extract site name (everything after "abre/open")
                    site_name = None
                    keywords = ["abre", "abrir", "open", "muestra", "lanza"]
                    for kw in keywords:
                        if kw in site_part:
                            potential_site = site_part.split(kw, 1)
                            if len(potential_site) > 1:
                                site_name = potential_site[1].strip()
                                break

                    if browser_name and site_name:
                        params['app_name'] = browser_name
                        params['site_name'] = site_name  # Store site separately for resolution
                        # URL will be resolved in the tool execution
                    else:
                        # Fallback to normal app opening
                        params['app_name'] = browser_name or "unknown"
            else:
                # Normal app opening (no URL)
                # Extract app name
                app_names = ["brave", "chrome", "firefox", "notepad", "calculator", "vscode", "spotify", "vlc", "edge", "terminal", "cmd", "powershell"]
                app_name = None
                for app in app_names:
                    if app in query_lower:
                        app_name = app
                        break
                params['app_name'] = app_name or "unknown"

                # Extract optional URL/args (anything after the app name)
                if app_name and app_name in query_lower:
                    parts = query_lower.split(app_name, 1)
                    if len(parts) > 1 and parts[1].strip():
                        params['args'] = parts[1].strip()

        elif tool_name == "close_application":
            # Extract app identifier
            app_names = ["brave", "chrome", "firefox", "notepad", "calculator", "vscode", "spotify", "vlc", "edge"]
            identifier = None
            for app in app_names:
                if app in query_lower:
                    identifier = app
                    break
            params['identifier'] = identifier or "unknown"
            params['force'] = "force" in query_lower or "fuerza" in query_lower

        elif tool_name == "open_directory":
            # Extract directory path from query
            # Look for paths (contains : or / or \)
            words = query.split()
            path = None

            # Check if there's a context entity (from follow-up detection)
            context_entity_name = intent.get('params', {}).get('context_entity')
            if context_entity_name:
                # Use context entity (NAVIGATION scope)
                entity = self.context_manager.get_entity(self.ContextScope.NAVIGATION, context_entity_name)
                if entity and entity.metadata.get('path'):
                    path = entity.metadata['path']
                    logger.info(f"Using context entity path: {path}")

            # Check for "actual" keyword (current directory)
            if not path and ("actual" in query_lower or "current" in query_lower):
                path = "."
            elif not path:
                for word in words:
                    # Check if looks like a path
                    if ':' in word or '/' in word or '\\' in word or word == '.':
                        path = word
                        break

                # If no path found, try to extract everything after keywords
                if not path:
                    # IMPROVED: Better keyword extraction with "donde esta X" pattern
                    location_keywords = ["donde esta", "dónde está", "ubicacion de", "ubicación de", "where is"]

                    # First try location pattern (e.g., "donde esta rag en el pc")
                    for loc_kw in location_keywords:
                        if loc_kw in query_lower:
                            parts = query_lower.split(loc_kw, 1)
                            if len(parts) > 1:
                                # Extract directory name (everything after "donde esta" until common stop words)
                                rest = parts[1].strip()
                                # Remove stop words like "en el pc", "i abrelo", etc.
                                for stop_word in [" en el pc", " i abrelo", " y abrelo", " en el ordenador", " en la pc"]:
                                    rest = rest.replace(stop_word, "")
                                # Clean up common articles
                                rest = rest.replace("el ", "").replace("la ", "").replace("los ", "").replace("las ", "").strip()
                                if rest:
                                    path = rest
                                    break

                    # If still not found, try open/show keywords
                    if not path:
                        keywords = ["abre", "abrir", "open", "muestra", "mostrar", "directorio", "carpeta", "folder"]
                        for kw in keywords:
                            if kw in query_lower:
                                parts = query.split(kw, 1)
                                if len(parts) > 1:
                                    potential_path = parts[1].strip()
                                    # Remove common words
                                    potential_path = potential_path.replace("el ", "").replace("la ", "").replace("directorio", "").replace("carpeta", "").strip()
                                    if potential_path:
                                        path = potential_path
                                        break

            # Resolve directory alias from memory (if not already resolved)
            if path and not (':' in path and os.path.exists(path)):
                resolved_path = self._resolve_directory_alias(path)
            else:
                resolved_path = path or "."

            params['path'] = resolved_path

            # Update context (NAVIGATION scope)
            if resolved_path and resolved_path != ".":
                self.context_manager.update_entity(
                    scope=self.ContextScope.NAVIGATION,
                    name=Path(resolved_path).name,
                    entity_type="directory",
                    metadata={"path": resolved_path}
                )

        elif tool_name == "open_claude_code":
            # Extract directory path
            path = None

            # Check for "actual" keyword
            if "actual" in query_lower or "current" in query_lower or "aquí" in query_lower or "here" in query_lower:
                path = "."
            else:
                # First check for full paths in the query
                words = query.split()
                for word in words:
                    if ':' in word or '/' in word or '\\' in word or word == '.':
                        path = word
                        break

                # If no path found, try to extract after "en" keyword
                # Support both " en " and direct match at end
                if not path:
                    # Pattern: "... en DIRECTORIO" or "... en el/la DIRECTORIO"
                    match = re.search(r'\ben\s+(?:el\s+|la\s+)?(\w+)', query_lower)
                    if match:
                        potential_path = match.group(1).strip()
                        # Remove noise words
                        for noise in ["directorio", "carpeta", "proyecto", "folder"]:
                            if potential_path == noise:
                                potential_path = None
                                break
                        if potential_path:
                            path = potential_path
                            logger.info(f"Extracted directory from 'en' keyword: {path}")

            # If no path specified, use current working directory
            # (typically /path/to/your/project\Proyectos\RAG when running JARVIS)
            if not path:
                path = os.getcwd()
                logger.info(f"No path specified, using current directory: {path}")
            else:
                # Resolve directory alias from memory
                path = self._resolve_directory_alias(path)

            params['path'] = path

        elif tool_name == "smart_launch":
            # Check if there's a context entity (from follow-up detection)
            context_entity_name = intent.get('params', {}).get('context_entity')
            if context_entity_name:
                # Use context entity
                clean_query = context_entity_name
                logger.info(f"Using context entity for smart_launch: {clean_query}")
            else:
                # Extract clean query (remove common words)
                # IMPORTANT: Use word boundaries to avoid removing parts of app names
                # e.g., "claude" should NOT have "la" removed
                clean_query = query_lower

                # Remove complete words only (with word boundaries)
                noise_words = ["abre", "abrir", "open", "muestra", "mostrar", "lanza", "launch"]
                for noise in noise_words:
                    # Match whole words only
                    clean_query = re.sub(r'\b' + noise + r'\b', '', clean_query)

                # Remove articles ONLY at the start/end
                clean_query = clean_query.strip()
                if clean_query.startswith('el '):
                    clean_query = clean_query[3:]
                if clean_query.startswith('la '):
                    clean_query = clean_query[3:]
                clean_query = clean_query.strip()

            # Extract browser preference if specified
            browser = "brave"  # Default
            if " en " in query_lower or " in " in query_lower:
                sep = " en " if " en " in query_lower else " in "
                parts = query_lower.split(sep, 1)
                if len(parts) == 2:
                    browser_part = parts[1].strip()
                    browsers = ["brave", "chrome", "firefox", "edge"]
                    for b in browsers:
                        if b in browser_part:
                            browser = b
                            # Remove browser from query
                            if not context_entity_name:
                                clean_query = parts[0].strip()
                                for noise in ["abre", "abrir", "open"]:
                                    clean_query = clean_query.replace(noise, "")
                                clean_query = clean_query.strip()
                            break

            # Only set query/browser if not already provided by intent
            if 'query' not in params:
                params['query'] = clean_query
            if 'browser' not in params:
                params['browser'] = browser
            params['persistent_memory'] = self.persistent_memory  # Pass persistent memory for preference learning

            # Update context (APPLICATION scope)
            self.context_manager.update_entity(
                scope=self.ContextScope.APPLICATION,
                name=clean_query,
                entity_type="application_or_website",
                metadata={"query": clean_query}
            )

        # RAG tools (Phase 1.2)
        elif tool_name == "ingest_document":
            # Extract file paths from query
            words = query.split()
            paths = []
            for word in words:
                # Check if looks like a path
                if '.' in word or '/' in word or '\\' in word:
                    paths.append(word)
            params['paths'] = paths if paths else ["."]

        elif tool_name == "search_rag":
            # Extract query (everything after "busca" or "search")
            search_words = ["busca", "search", "encuentra", "find"]
            for sw in search_words:
                if sw in query_lower:
                    parts = query.split(sw, 1)
                    if len(parts) > 1:
                        params['query'] = parts[1].strip()
                        break
            if 'query' not in params:
                params['query'] = query
            params['top_k'] = 5

        elif tool_name == "delete_rag_doc":
            # Extract filename
            words = query.split()
            if words:
                params['file_path'] = words[-1]

        elif tool_name in ["list_rag_docs", "rag_stats"]:
            # No params needed
            pass

        elif tool_name == "git_update":
            # Determine operation (pull, push, fetch, sync)
            if "push" in query_lower:
                params['operation'] = "push"
            elif "fetch" in query_lower:
                params['operation'] = "fetch"
            elif "sync" in query_lower or ("pull" in query_lower and "push" in query_lower):
                params['operation'] = "sync"
            else:
                params['operation'] = "pull"  # Default

            # Extract repo path or directory
            path = None

            # Check for multi-repo mode
            # Detect: "todas las repos", "todos los repos", "all repos", etc.
            multi_repo = False
            multi_keywords = ["todas las repos", "todos los repos", "las repos", "los repos",
                            "all repos", "todas", "todos"]
            for keyword in multi_keywords:
                if keyword in query_lower:
                    multi_repo = True
                    break

            # Extract path from query - better logic
            # Priority: Full paths first, then aliases

            # 1. Look for explicit full paths FIRST
            words = query.split()
            for word in words:
                # Full path detection (C:\..., /home/..., .\..., etc.)
                if ':' in word or word.startswith('/') or word.startswith('\\') or word == '.':
                    path = word
                    break

            # 2. If no full path, check for directory names after "de"
            if not path and " de " in query_lower:
                # Extract everything after "de"
                parts = query.split(" de ", 1)
                if len(parts) == 2:
                    potential_path = parts[1].strip()
                    # Remove trailing words like "en git", "actualizame"
                    potential_path = potential_path.split()[0] if potential_path else ""
                    if potential_path:
                        path = potential_path

            # 3. Fallback: Try known aliases
            if not path:
                known_aliases = ["rag", "security", "sec+", "lab", "desktop", "ai-security"]
                for alias in known_aliases:
                    if alias in query_lower:
                        path = alias
                        break

            # Resolve directory alias from memory
            if path:
                resolved_path = self._resolve_directory_alias(path)
                params['repo_path'] = resolved_path
            else:
                # Default to current directory
                params['repo_path'] = None  # Will use current dir

            params['multi_repo'] = multi_repo

        elif tool_name == "gmail":
            # Get operation from intent params (already determined in _detect_intent_regex)
            operation = intent.get('params', {}).get('operation', 'list')
            params['operation'] = operation

            # Extract specific parameters based on operation
            if operation == "search":
                # Extract search query
                # Remove action keywords to get clean query
                clean_query = query_lower
                for keyword in ['busca', 'encuentra', 'search', 'find', 'emails', 'correos', 'mails']:
                    clean_query = clean_query.replace(keyword, '').strip()

                # Common patterns
                if 'de ' in clean_query or 'from ' in clean_query:
                    # Extract email address or name after "de"/"from"
                    for sep in ['de ', 'from ']:
                        if sep in clean_query:
                            parts = clean_query.split(sep, 1)
                            if len(parts) > 1:
                                sender = parts[1].strip()
                                params['query'] = f"from:{sender}"
                                break
                elif 'sin leer' in clean_query or 'no leido' in clean_query or 'unread' in clean_query:
                    params['query'] = "is:unread"
                else:
                    params['query'] = clean_query if clean_query else None

                params['max_results'] = 10

            elif operation == "read":
                # Extract message_id (usually provided explicitly)
                id_match = re.search(r'[a-f0-9]{16,}', query_lower)
                if id_match:
                    params['message_id'] = id_match.group()
                else:
                    params['message_id'] = None

            elif operation == "send":
                # Extract to, subject, body
                # This is complex - for now, just pass the query
                params['to'] = None
                params['subject'] = None
                params['body'] = None

            elif operation == "list":
                # List recent emails
                params['max_results'] = 10

            elif operation == "delete":
                # Extract max_results (number of emails to delete)
                # Check for singular indicators first
                singular_keywords = ['el ultimo', 'el último', 'la ultima', 'la última', 'ultimo', 'último', 'the last']
                if any(kw in query_lower for kw in singular_keywords):
                    params['max_results'] = 1
                else:
                    # Try to find explicit number (e.g., "borra 45 emails")
                    number_match = re.search(r'\b(\d+)\b', query_lower)
                    if number_match:
                        params['max_results'] = int(number_match.group(1))
                    else:
                        # Default to 1 if no explicit number
                        params['max_results'] = 1

                # Extract sender/query if specified
                sender_query = None

                # Pattern 1: "de X" or "from X" (e.g., "borra email de randstad")
                if ' de ' in query_lower or ' from ' in query_lower:
                    for separator in [' de ', ' from ']:
                        if separator in query_lower:
                            parts = query_lower.split(separator, 1)
                            if len(parts) > 1:
                                sender = parts[1].strip()
                                # Clean sender from noise words
                                for noise in ['email', 'emails', 'correo', 'correos', 'mail', 'mails', 'mensaje', 'mensajes']:
                                    sender = sender.replace(noise, '').strip()
                                if sender:
                                    sender_query = f"from:{sender}"
                                break

                params['query'] = sender_query

        elif tool_name == "drive_bulk_download":
            # Parameters already extracted in _detect_intent_regex
            # Just pass them through from intent
            if 'file_type' in intent.get('params', {}):
                params['file_type'] = intent['params']['file_type']
            if 'compression_format' in intent.get('params', {}):
                params['compression_format'] = intent['params']['compression_format']

        return params

    def _format_tool_response(self, tool_name: str, result) -> str:
        """Format tool result into human-readable response.

        Args:
            tool_name: Tool that was executed
            result: ToolResult object

        Returns:
            Formatted response string
        """
        if tool_name == "read_file":
            metadata = result.metadata
            content = result.data[:500] if len(result.data) > 500 else result.data
            truncated = " (truncado)" if metadata.get('truncated') or len(result.data) > 500 else ""
            return f"Contenido del archivo {metadata['path']}{truncated}:\n\n{content}"

        elif tool_name == "list_directory":
            metadata = result.metadata
            items = result.data
            response = f"Directorio: {metadata['path']}\n"
            response += f"Total: {metadata['count']} items ({metadata['files']} archivos, {metadata['directories']} directorios)\n\n"

            for item in items[:10]:
                icon = "[DIR]" if item['type'] == 'directory' else "[FILE]"
                response += f"{icon} {item['name']}\n"

            if len(items) > 10:
                response += f"\n... y {len(items) - 10} más"

            return response

        elif tool_name == "get_file_info":
            info = result.data
            return f"""Información del archivo:
- Nombre: {info['name']}
- Tipo: {info['type']}
- Tamaño: {info['size_human']}
- Modificado: {info['modified']}
- Permisos: {info['permissions']}"""

        elif tool_name == "system_info":
            info = result.data
            platform = info['platform']
            response = f"Sistema: {platform['system']} {platform['release']}\n"
            response += f"Máquina: {platform['machine']}\n"
            response += f"Python: {platform['python_version']}\n"

            if 'cpu' in info:
                cpu = info['cpu']
                response += f"\nCPU: {cpu['logical_cores']} cores, {cpu['usage_percent']}% uso\n"

            if 'memory' in info:
                mem = info['memory']
                response += f"Memoria: {mem['used_gb']:.2f}GB / {mem['total_gb']:.2f}GB ({mem['percent_used']}%)\n"

            if 'disk' in info:
                disk = info['disk']
                response += f"Disco: {disk['used_gb']:.2f}GB / {disk['total_gb']:.2f}GB ({disk['percent_used']}%)"

            return response

        elif tool_name == "list_processes":
            processes = result.data
            metadata = result.metadata
            response = f"Top {len(processes)} procesos (total: {metadata['total_processes']}):\n\n"

            for proc in processes:
                response += f"- {proc['name']} (PID: {proc['pid']}, CPU: {proc['cpu_percent']}%, Mem: {proc['memory_percent']:.2f}%)\n"

            return response

        # SmartLauncher tool
        elif tool_name == "smart_launch":
            data = result.data

            # Check if it was a Google search fallback
            if data.get('search_fallback'):
                search_query = data.get('search_query', 'query')
                return f"🔍 Buscando en Google: '{search_query}'"

            # Regular resource opened
            resource_type = data.get('type', 'resource')
            if resource_type == 'native_app':
                path = data.get('path', '')
                app_name = Path(path).stem if path else 'unknown'
                return f"✅ App abierta: {app_name}"
            elif resource_type == 'web_service':
                url = data.get('url', '')
                return f"🌐 Abierto en navegador: {url}"
            elif resource_type == 'directory':
                path = data.get('path', 'unknown')
                return f"📁 Directorio abierto: {path}"
            elif resource_type == 'file':
                path = data.get('path', 'unknown')
                return f"📄 Archivo abierto: {Path(path).name}"
            else:
                return "✅ Recurso abierto"

        # Application tools
        elif tool_name == "open_application":
            data = result.data
            app = data.get('application', 'unknown')
            return f"✅ Aplicación abierta: {app}"

        elif tool_name == "close_application":
            data = result.data
            app = data.get('process_name', 'unknown')
            pid = data.get('pid', 'N/A')
            forced = " (forzado)" if data.get('forced') else ""
            return f"✅ Aplicación cerrada: {app} (PID: {pid}){forced}"

        elif tool_name == "open_directory":
            data = result.data
            path = data.get('path', 'unknown')
            return f"✅ Directorio abierto: {path}"

        elif tool_name == "open_claude_code":
            data = result.data
            path = data.get('path', 'unknown')
            return f"✅ Claude Code abierto en: {path}\n   Terminal nueva iniciada"

        # RAG tools (Phase 1.2)
        elif tool_name == "ingest_document":
            data = result.data
            response = f"✅ Documentos ingestados: {data['files_ingested']}\n"
            response += f"📦 Chunks creados: {data['chunks_created']}\n\n"
            response += "Archivos procesados:\n"
            for i, file_path in enumerate(data['files'][:10], 1):
                response += f"  {i}. {Path(file_path).name}\n"
            if len(data['files']) > 10:
                response += f"  ... y {len(data['files']) - 10} más\n"
            return response

        elif tool_name == "search_rag":
            data = result.data
            results = data['results']
            response = f"🔍 Resultados para '{data['query']}': {data['results_count']} encontrado(s)\n\n"

            for res in results:
                response += f"{res['rank']}. {Path(res['file']).name} (score: {res['score']:.3f})\n"
                response += f"   {res['text_preview']}\n\n"

            return response.strip()

        elif tool_name == "list_rag_docs":
            data = result.data
            total = data['total_documents']

            if total == 0:
                return "📚 El índice RAG está vacío. Ingiere documentos primero."

            response = f"📚 Documentos en el índice RAG: {total}\n\n"

            for i, doc in enumerate(data['documents'][:20], 1):
                response += f"{i}. {Path(doc['file_path']).name}\n"
                response += f"   Chunks: {doc['chunks']}, Tokens: {doc['tokens']}\n"

            if total > 20:
                response += f"\n... y {total - 20} más documentos\n"

            return response

        elif tool_name == "delete_rag_doc":
            data = result.data
            response = "🗑️ Documento eliminado del índice RAG\n"
            response += f"Chunks removidos: {data['chunks_removed']}"
            return response

        elif tool_name == "rag_stats":
            stats = result.data
            response = "📊 Estadísticas del Índice RAG:\n\n"
            response += f"📄 Documentos: {stats['total_documents']}\n"
            response += f"📦 Chunks: {stats['total_chunks']}\n"
            response += f"🔢 Tokens: {stats['total_tokens']}\n"
            response += f"📐 Dimensión: {stats['dimension']}\n"
            response += f"💾 Tamaño: {stats.get('storage_size_mb', 0):.2f} MB"
            return response

        elif tool_name == "download_youtube_subtitle":
            data = result.data
            response = "✅ Subtítulos descargados de YouTube\n\n"
            response += f"📹 Video: {data['video_title']}\n"
            response += f"🌐 Idioma: {data['language']}\n"
            response += f"📄 Archivo: {Path(data['file_path']).name}\n"
            response += f"📍 Ubicación: {data['file_path']}\n"
            response += f"📏 Tamaño: {data['transcript_length']:,} caracteres"
            return response

        # Google Drive tools
        elif tool_name == "drive_bulk_download":
            data = result.data
            response = "✅ Descarga de Google Drive completada\n\n"
            response += f"📦 Archivo: {Path(data['output_file']).name}\n"
            response += f"📁 Ubicación: {data['output_file']}\n"
            response += f"📊 Archivos descargados: {data['downloaded']} de {data['total_files']}\n"
            if data['failed'] > 0:
                response += f"❌ Fallidos: {data['failed']}\n"
            response += f"💾 Tamaño: {data['file_size_mb']} MB\n"
            response += f"📦 Formato: {data['compression_format'].upper()}"
            return response

        # Git tools
        elif tool_name == "git_commit":
            data = result.data

            # Check if this is preparation phase (needs user choice)
            if data.get('needs_user_choice'):
                response = data['status_output'] + "\n\n"
                response += "📝 Mensaje de commit propuesto:\n"
                response += "─" * 60 + "\n"
                response += data['proposed_message'] + "\n"
                response += "─" * 60 + "\n\n"
                response += "❓ ¿Cómo quieres proceder?\n\n"
                response += "1️⃣ Commit en rama actual (main)\n"
                response += "2️⃣ Crear nueva rama y hacer commit ahí\n\n"
                response += "También puedes elegir si quieres hacer push automáticamente o no."
                return response

            # Commit completed
            elif data.get('commit_hash'):
                response = "✅ Commit creado exitosamente\n\n"
                response += f"📌 Hash: {data['commit_hash']}\n"
                response += f"🌿 Rama: {data['branch']}\n"

                if data.get('pushed'):
                    response += f"🚀 Push a origin/{data['branch']}: ✅ Completado"
                elif 'push_error' in data:
                    response += f"⚠️ Push falló: {data['push_error']}"
                else:
                    response += "📋 Push pendiente (hazlo manualmente con 'git push')"

                return response

            else:
                return "Preparando commit..."

        elif tool_name == "git_status":
            data = result.data
            output = data.get('output', '')

            if not data.get('has_changes'):
                return "✅ Working tree limpio - No hay cambios para hacer commit"

            response = "📊 Estado de Git:\n\n"
            response += output if output else "Sin cambios"
            return response

        elif tool_name == "git_update":
            data = result.data

            # Multi-repo mode
            if data.get('multi_repo'):
                results = data.get('results', [])
                total = data.get('total_repos', 0)
                operation = data.get('operation', 'update')

                response = f"🔄 Actualización de {total} repositorio(s) ({operation}):\n\n"

                for repo_result in results:
                    repo_name = repo_result.get('repo_name', 'unknown')
                    success = repo_result.get('success', False)

                    if success:
                        icon = "✅"
                        if repo_result.get('already_up_to_date'):
                            status = "ya estaba actualizado"
                        elif repo_result.get('nothing_to_push'):
                            status = "nada que hacer push"
                        else:
                            status = "actualizado correctamente"
                    else:
                        icon = "❌"
                        status = f"error: {repo_result.get('error', 'unknown')}"

                    response += f"{icon} {repo_name}: {status}\n"

                return response

            # Single repo mode
            else:
                repo_name = data.get('repo_name', 'repositorio')
                operation = data.get('operation', 'update')
                branch = data.get('branch', 'unknown')
                success = data.get('success', False)

                if not success:
                    error = data.get('error', 'unknown error')
                    response = f"❌ Error en git {operation}:\n{error}"

                    # Add helpful suggestions if merge conflict
                    if data.get('has_merge_conflict'):
                        conflicting_files = data.get('conflicting_files', [])
                        suggested_actions = data.get('suggested_actions', [])

                        response += "\n\n⚠️ **Conflicto de Merge**\n"
                        if conflicting_files:
                            response += "\nArchivos en conflicto:\n"
                            for file in conflicting_files[:5]:
                                response += f"  - {file}\n"

                        if suggested_actions:
                            response += "\n💡 **Opciones:**\n"
                            for i, action in enumerate(suggested_actions, 1):
                                response += f"{i}. {action['description']}\n"
                            response += "\nDime qué quieres hacer (ej: 'haz commit primero', 'stash los cambios', etc.)"

                    return response

                # Build response based on operation
                if operation == "pull":
                    base_msg = f"✅ {repo_name} (rama: {branch})\n"

                    if data.get('already_up_to_date'):
                        base_msg += "Ya está actualizado con el remoto"
                    else:
                        output = data.get('output', '').strip()
                        base_msg += f"Actualizado\n\n{output}"

                    # Add warning if there are local uncommitted changes
                    if data.get('has_local_changes'):
                        count = data.get('local_changes_count', 0)
                        base_msg += f"\n\n⚠️ Tienes {count} archivo(s) con cambios locales sin commit"

                    return base_msg

                elif operation == "push":
                    if data.get('nothing_to_push'):
                        return f"✅ {repo_name} (rama: {branch})\nTodo está actualizado, nada que hacer push"
                    else:
                        output = data.get('output', '').strip()
                        return f"✅ Push completado en {repo_name} (rama: {branch})\n\n{output}"

                elif operation == "fetch":
                    output = data.get('output', '').strip()
                    return f"✅ Fetch completado en {repo_name}\n\n{output if output else 'Sin cambios remotos'}"

                elif operation == "sync":
                    pull_result = data.get('pull', {})
                    push_result = data.get('push', {})
                    response = f"✅ Sync completado en {repo_name} (rama: {branch})\n\n"
                    response += "📥 Pull: "
                    response += "ya actualizado" if pull_result.get('already_up_to_date') else "cambios descargados"
                    response += "\n📤 Push: "
                    response += "nada que subir" if push_result.get('nothing_to_push') else "cambios subidos"
                    return response

                return f"✅ Operación '{operation}' completada en {repo_name}"

        elif tool_name == "gmail":
            data = result.data
            operation = data.get('message', '')

            # List/Search operations
            if 'emails' in data:
                emails = data.get('emails', [])
                count = data.get('count', 0)
                query = data.get('query', '')

                if count == 0:
                    return "No se encontraron emails" + (f" con el query '{query}'" if query else "")

                response = f"{operation}\n\n"
                for i, email in enumerate(emails[:5], 1):  # Show max 5
                    from_addr = email.get('from', 'Desconocido')
                    subject = email.get('subject', 'Sin asunto')
                    date = email.get('date', '')
                    msg_id = email.get('id', '')

                    response += f"{i}. De: {from_addr}\n"
                    response += f"   Asunto: {subject}\n"
                    response += f"   Fecha: {date}\n"
                    response += f"   ID: {msg_id}\n\n"

                if count > 5:
                    response += f"... y {count - 5} emails más"

                return response

            # Read operation
            elif 'body' in data:
                from_addr = data.get('from', 'Desconocido')
                subject = data.get('subject', 'Sin asunto')
                date = data.get('date', '')
                body = data.get('body', '')
                body_length = data.get('body_length', 0)

                response = f"Email leído:\n\n"
                response += f"De: {from_addr}\n"
                response += f"Asunto: {subject}\n"
                response += f"Fecha: {date}\n\n"
                response += f"Contenido:\n{body}\n"

                if body_length > 1000:
                    response += f"\n(Mostrando primeros 1000 caracteres de {body_length})"

                return response

            # Send operation
            elif 'to' in data:
                to = data.get('to', '')
                subject = data.get('subject', '')
                return f"Email enviado a {to}\nAsunto: {subject}"

            # Delete operation
            elif 'deleted_count' in data:
                deleted = data.get('deleted_count', 0)
                failed = data.get('failed_count', 0)
                total = data.get('total_found', 0)

                response = f"Borrados {deleted} de {total} emails encontrados"
                if failed > 0:
                    response += f"\n(Fallos: {failed})"

                return response

            # Fallback
            return operation

        else:
            # Generic response
            return f"Operación completada:\n\n{result.data}"

    def _handle_search(self, intent: dict[str, Any]) -> dict[str, Any]:
        """Handle search requests.

        Args:
            intent: Intent dict with search query

        Returns:
            Response dict
        """
        query = intent['params']['query']

        # Extract search term (simple heuristic)
        search_keywords = ["busca", "search", "encuentra", "find"]
        search_term = query
        for kw in search_keywords:
            if kw in query.lower():
                search_term = query.lower().split(kw, 1)[1].strip()
                break

        # Remove "en google" / "in google" if present
        search_term = re.sub(r'\ben\s+google\b', '', search_term, flags=re.IGNORECASE).strip()
        search_term = re.sub(r'\bin\s+google\b', '', search_term, flags=re.IGNORECASE).strip()

        # Perform hybrid search
        results = self.global_search.search(
            query=search_term,
            mode=SearchMode.HYBRID,
            max_results=10
        )

        if results:
            answer = f"Encontré {len(results)} resultados para '{search_term}':\n\n"
            for i, result in enumerate(results[:5], 1):
                if result.get('type') == 'metadata':
                    answer += f"{i}. [FILE] {result['name']} ({result.get('size_human', 'N/A')})\n"
                else:
                    answer += f"{i}. [MATCH] {Path(result['file']).name}:{result.get('line', 0)}\n"

            if len(results) > 5:
                answer += f"\n... y {len(results) - 5} más"
        else:
            answer = f"No encontré resultados para '{search_term}'"

        return {
            "success": len(results) > 0,
            "answer": answer,
            "search_results": results,
            "intent": intent
        }

    def _handle_directory_path_query(self, intent: dict[str, Any]) -> dict[str, Any]:
        """Handle queries asking for directory locations/paths.

        Uses dynamic directory search across the PC instead of hardcoded aliases.

        Args:
            intent: Intent dict with query

        Returns:
            Response dict with directory path(s)
        """
        query = intent['params']['query']
        query_lower = query.lower()

        # Extract directory name from query
        # Common patterns: "donde esta X", "dónde está la carpeta X", "ubicación de X", etc.
        # Try to extract directory name
        directory_name = None

        # Pattern 1: "donde/dónde está/esta (la carpeta/el proyecto) X"
        match = re.search(r'(?:donde|dónde)\s+(?:está|esta)\s+(?:(?:la\s+carpeta|el\s+proyecto)\s+)?(\w+)', query_lower)
        if match:
            directory_name = match.group(1)

        # Pattern 2: "ubicación/ubicacion de (la carpeta) X"
        if not directory_name:
            match = re.search(r'ubicaci[oó]n\s+de\s+(?:la\s+carpeta\s+)?(\w+)', query_lower)
            if match:
                directory_name = match.group(1)

        # Pattern 3: "ruta de (la carpeta) X"
        if not directory_name:
            match = re.search(r'ruta\s+de\s+(?:la\s+carpeta\s+)?(\w+)', query_lower)
            if match:
                directory_name = match.group(1)

        # Pattern 4: "directorio exacto" (follow-up question, check context)
        if not directory_name and ('directorio' in query_lower or 'ruta' in query_lower):
            # First check conversation context manager (NAVIGATION scope)
            recent_entity = self.context_manager.get_most_recent_entity(self.ContextScope.NAVIGATION)
            if recent_entity and recent_entity.entity_type == "directory":
                directory_name = recent_entity.name
                logger.info(f"Using recent context entity: {directory_name}")
            else:
                # Fallback: Check conversation history
                recent_messages = self.memory.get_context(max_messages=3)
                for msg in reversed(recent_messages):
                    if msg['role'] == 'user':
                        # Look for previous directory query
                        for pattern in [
                            r'(?:donde|dónde)\s+(?:está|esta)\s+(?:(?:la\s+carpeta|el\s+proyecto)\s+)?(\w+)',
                            r'ubicaci[oó]n\s+de\s+(?:la\s+carpeta\s+)?(\w+)',
                            r'proyecto\s+(\w+)',
                            r'carpeta\s+(\w+)'
                        ]:
                            match = re.search(pattern, msg['content'].lower())
                            if match:
                                directory_name = match.group(1)
                                break
                        if directory_name:
                            break

        if not directory_name:
            return {
                "success": False,
                "answer": "No pude identificar qué carpeta estás buscando. Por favor especifica el nombre de la carpeta.",
                "intent": intent
            }

        # Execute find_directory tool
        logger.info(f"Searching for directory: {directory_name}")

        result = self.tool_registry.execute_tool(
            "find_directory",
            directory_name=directory_name,
            max_results=5,
            search_depth=4
        )

        if result.success and result.data:
            results = result.data.get('results', [])
            count = result.data.get('count', 0)

            if count == 1:
                # Single result - provide direct answer
                path = results[0]
                answer = f"📂 Encontré la carpeta '{directory_name}':\n\n`{path}`"

                # Update context with found directory (NAVIGATION scope)
                self.context_manager.update_entity(
                    scope=self.ContextScope.NAVIGATION,
                    name=directory_name,
                    entity_type="directory",
                    metadata={"path": path}
                )

            elif count > 1:
                # Multiple results - show all
                answer = f"📂 Encontré {count} ubicaciones para '{directory_name}':\n\n"
                for i, path in enumerate(results, 1):
                    answer += f"{i}. `{path}`\n"

                # Update context with first result (NAVIGATION scope)
                self.context_manager.update_entity(
                    scope=self.ContextScope.NAVIGATION,
                    name=directory_name,
                    entity_type="directory",
                    metadata={"path": results[0], "multiple_paths": results}
                )

            else:
                answer = f"No encontré la carpeta '{directory_name}' en el sistema."

            return {
                "success": True,
                "answer": answer,
                "directory_paths": results,
                "directory_name": directory_name,
                "intent": intent
            }
        else:
            # Search failed or no results
            error = result.error if hasattr(result, 'error') else "Error desconocido"
            answer = f"No pude encontrar la carpeta '{directory_name}'.\n\n"
            answer += f"Razón: {error}"

            return {
                "success": False,
                "answer": answer,
                "directory_name": directory_name,
                "intent": intent
            }

    def _handle_question(self, query: str) -> dict[str, Any]:
        """Handle questions using RAG + LLM (hybrid approach).

        Args:
            query: User question

        Returns:
            Response dict
        """
        if not self.config.rag_enabled:
            return {
                "success": False,
                "answer": "RAG desactivado en la configuración.",
                "intent": {"type": "question"}
            }

        # Initialize RAG
        self._init_rag()

        if not self.rag_pipeline:
            return {
                "success": False,
                "answer": "RAG no disponible.",
                "intent": {"type": "question"}
            }

        # Query RAG with LLM fallback
        try:
            # Obtener historial conversacional reciente (últimos 5 mensajes)
            conversation_history = self.memory.get_context(max_messages=5)

            # NUEVO: Usar force_llm_response=True para que siempre use el LLM
            # incluso cuando no hay contexto relevante en RAG
            result = self.rag_pipeline.query(
                query,
                top_k=self.config.rag_top_k,
                context_budget=self.config.rag_context_budget,
                temperature=0.7,  # Cambiado de 0.0 a 0.7 para respuestas más naturales
                force_llm_response=True,  # NUEVO: Forzar respuesta LLM siempre
                conversation_history=conversation_history  # Pasar historial conversacional
            )

            return {
                "success": True,
                "answer": result['answer'],
                "rag_result": result,
                "intent": {"type": "question"}
            }
        except Exception as e:
            logger.error(f"RAG query failed: {e}")
            return {
                "success": False,
                "answer": f"Error consultando RAG: {str(e)}",
                "intent": {"type": "question"}
            }

    def get_conversation_history(self, last_n: int = 10) -> list[dict[str, Any]]:
        """Get recent conversation history.

        Args:
            last_n: Number of recent messages

        Returns:
            List of message dicts
        """
        return self.memory.get_recent_messages(last_n)

    def clear_conversation_history(self):
        """Clear conversation memory."""
        self.memory.clear()
        logger.info("Conversation history cleared")

    def list_available_tools(self) -> list[str]:
        """List all available tools.

        Returns:
            List of tool names
        """
        return self.tool_registry.list_tools()

    def get_tool_info(self, tool_name: str) -> dict[str, Any] | None:
        """Get information about a specific tool.

        Args:
            tool_name: Tool name

        Returns:
            Tool info dict or None
        """
        return self.tool_registry.get_tool_info(tool_name)

    def get_stats(self) -> dict[str, Any]:
        """Get orchestrator statistics.

        Returns:
            Statistics dict
        """
        return {
            'tools': self.tool_registry.get_stats(),
            'memory': {
                'messages': len(self.memory.short_term),
                'buffer_size': self.memory.buffer_size
            },
            'security': {
                'permission_level': self.security.permission_level.name,
                'audit_enabled': self.security.audit_logger is not None
            },
            'voice': {
                'input_enabled': self.voice_input is not None,
                'output_enabled': self.voice_output is not None,
                'wake_word': self.config.wake_word if self.config.wake_word_enabled else None
            },
            'rag': {
                'enabled': self.config.rag_enabled,
                'available': RAG_AVAILABLE,
                'initialized': self.rag_pipeline is not None
            }
        }

    def handle_user_choice(
        self,
        choice: str,
        previous_response: dict[str, Any],
        additional_params: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Handle user's choice after an interactive tool presented options.

        Args:
            choice: User's chosen option value
            previous_response: Previous response with interactive options
            additional_params: Additional parameters (e.g., new_branch_name)

        Returns:
            Response dict with final results
        """
        try:
            interactive_type = previous_response.get("interactive_type", "generic")
            proposed_data = previous_response.get("proposed_data", {})
            tool_result = previous_response.get("tool_result", {})

            logger.info(f"Handling user choice '{choice}' for interactive type '{interactive_type}'")

            # GIT UPDATE CONFLICT RESOLUTION (both local changes and conflicts)
            if interactive_type in ("git_update_conflict", "git_update_local_changes"):
                repo_path = proposed_data.get("repo_path")
                branch = proposed_data.get("branch")
                operation = proposed_data.get("operation", "pull")

                if not repo_path:
                    return {
                        "success": False,
                        "answer": "Error: No se pudo determinar la ruta del repositorio"
                    }

                # Get additional params
                new_branch_name = additional_params.get("new_branch_name") if additional_params else None

                # Call GitUpdateTool.confirm_and_retry()
                tool_obj = self.tool_registry.tools.get("git_update")
                if not tool_obj:
                    return {
                        "success": False,
                        "answer": "Error: No se encontró la herramienta git_update"
                    }

                # Get the tool instance from function.__self__
                # (Tool.function is a bound method, so __self__ gives us the instance)
                git_update_tool = tool_obj.function.__self__

                # Execute chosen action
                result = git_update_tool.confirm_and_retry(
                    choice=choice,
                    repo_path=repo_path,
                    branch=branch,
                    new_branch_name=new_branch_name,
                    operation=operation
                )

                if result.success:
                    # Format success message
                    pre_action = result.data.get("pre_action", "")
                    repo_name = result.data.get("repo_name", "repositorio")

                    if pre_action == "commit":
                        answer = f"✅ Commit realizado y repositorio '{repo_name}' actualizado correctamente"
                    elif pre_action == "new_branch_commit":
                        new_branch = result.data.get("new_branch", "")
                        answer = f"✅ Rama '{new_branch}' creada, commit realizado y actualizado"
                    elif pre_action == "stash":
                        if result.data.get("stash_conflicts"):
                            answer = "⚠️  Repositorio actualizado pero hay conflictos al restaurar el stash. Resuélvelos manualmente."
                        else:
                            answer = "✅ Cambios guardados temporalmente, repositorio actualizado y cambios restaurados"
                    else:
                        answer = f"✅ Repositorio '{repo_name}' actualizado correctamente"

                    return {
                        "success": True,
                        "answer": answer,
                        "tool_result": result.to_dict()
                    }
                else:
                    return {
                        "success": False,
                        "answer": f"Error: {result.error}",
                        "tool_result": result.to_dict()
                    }

            # GIT COMMIT (existing handling - puede que ya exista en otro método)
            elif interactive_type == "git_commit":
                # This might be handled elsewhere already
                return {
                    "success": False,
                    "answer": "Git commit handling not implemented in this method yet"
                }

            # SMART LAUNCH CHOICE
            elif interactive_type == "smart_launch_choice":
                # User selected an option from SmartLauncher
                original_query = proposed_data.get("original_query")
                browser = proposed_data.get("browser", "brave")
                matches = proposed_data.get("matches", [])
                logger.debug(f"handle_user_choice - smart_launch_choice: choice={choice}, original_query={original_query}, browser={browser}, matches={len(matches)}")

                # Validate choice
                try:
                    choice_num = int(choice)
                    logger.debug(f"handle_user_choice - Parsed choice_num={choice_num}")
                except ValueError:
                    logger.debug(f"handle_user_choice - ValueError parsing choice: {choice}")
                    return {
                        "success": False,
                        "answer": "Por favor elige un número válido"
                    }

                if not (1 <= choice_num <= len(matches)):
                    logger.debug(f"handle_user_choice - Choice out of range: {choice_num} not in 1-{len(matches)}")
                    return {
                        "success": False,
                        "answer": f"Opción inválida. Elige entre 1 y {len(matches)}"
                    }

                # Execute SmartLauncher with the chosen option
                logger.debug(f"handle_user_choice - Calling tool_registry.execute_tool('smart_launch', query={original_query}, browser={browser}, choice={choice_num})")
                result = self.tool_registry.execute_tool(
                    "smart_launch",
                    query=original_query,
                    browser=browser,
                    persistent_memory=self.persistent_memory,
                    choice=choice_num
                )
                logger.debug(f"handle_user_choice - Tool execution result: success={result.success}, error={result.error}")

                if result.success:
                    chosen = matches[choice_num - 1]
                    return {
                        "success": True,
                        "answer": f"✅ Abierto: {chosen['display']}\n\n💡 Si eliges esta opción 2+ veces, la recordaré automáticamente.",
                        "tool_result": result.to_dict()
                    }
                else:
                    return {
                        "success": False,
                        "answer": f"Error abriendo el recurso: {result.error}",
                        "tool_result": result.to_dict()
                    }

            # GENERIC/UNKNOWN
            else:
                return {
                    "success": False,
                    "answer": f"Tipo de interacción desconocido: {interactive_type}"
                }

        except Exception as e:
            logger.error(f"Error handling user choice: {e}")
            traceback.print_exc()
            return {
                "success": False,
                "answer": f"Error procesando tu elección: {str(e)}"
            }

    def listen_and_respond(self):
        """Continuous listening loop with wake word detection.

        This is the main voice interaction loop.
        """
        self._init_voice_input()
        self._init_voice_output()

        logger.info(f"Starting continuous listening (wake word: '{self.config.wake_word}')")
        self.voice_output.speak(f"JARVIS activado. Di '{self.config.wake_word}' para comenzar.")

        def on_transcription(text: str):
            """Handle transcribed text."""
            logger.info(f"Heard: {text}")

            # Check wake word
            if self.wake_word_detector:
                detected, matched_word = self.wake_word_detector.detect(text)
                if detected:
                    self.voice_output.speak("Sí, te escucho")

                    # Listen for actual query
                    logger.info("Wake word detected, listening for query...")
                    query = self.voice_input.listen_once(duration=5)

                    if query:
                        response = self.process_query(query, use_voice=True)
                        logger.info(f"Response: {response['answer']}")

        # Start continuous listening
        self.voice_input.start_continuous_listening(
            callback=on_transcription,
            chunk_duration=3
        )

        # Keep running
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            logger.info("Stopping JARVIS...")
            self.voice_input.stop_listening()
