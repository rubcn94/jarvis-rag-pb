#!/usr/bin/env python3
"""RAG System - Full Desktop Application with PyQt6."""
import logging
import os
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

# Add project root to path (bin/ parent directory)
sys.path.insert(0, str(Path(__file__).parent.parent))


# ── Auto-install on first run ─────────────────────────────────────────────────
_BACKGROUND_DEPS = [
    ("faiss",                 "faiss-cpu>=1.12.0"),
    ("sentence_transformers", "sentence-transformers>=2.3.1"),
    ("rank_bm25",             "rank-bm25>=0.2.2"),
    ("numpy",                 "numpy>=1.24.3"),
    ("tiktoken",              "tiktoken>=0.5.2"),
    ("PyPDF2",                "PyPDF2>=3.0.1"),
    ("bs4",                   "beautifulsoup4>=4.12.0"),
    ("requests",              "requests>=2.31.0"),
    ("click",                 "click>=8.1.7"),
    ("rich",                  "rich>=13.7.0"),
    ("tqdm",                  "tqdm>=4.66.1"),
    ("psutil",                "psutil>=5.9.0"),
    ("dotenv",                "python-dotenv>=1.0.0"),
]


def _can_import(mod):
    try:
        __import__(mod)
        return True
    except ImportError:
        return False


def _bootstrap():
    """Phase 1 (blocking): ensure PyQt6. Returns list of other missing packages."""
    if not _can_import("PyQt6"):
        print("Instalando PyQt6 (requerido para la interfaz)...")
        try:
            subprocess.check_call(
                [sys.executable, "-m", "pip", "install", "PyQt6>=6.6.0"],
                stdout=sys.stdout, stderr=sys.stderr,
            )
        except subprocess.CalledProcessError:
            print("[ERROR] No se pudo instalar PyQt6. Instala manualmente y vuelve a ejecutar.")
            sys.exit(1)
        os.execv(sys.executable, [sys.executable] + sys.argv)

    return [pkg for mod, pkg in _BACKGROUND_DEPS if not _can_import(mod)]


_MISSING_DEPS = _bootstrap()
# ─────────────────────────────────────────────────────────────────────────────

from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

try:
    from dotenv import load_dotenv, set_key
    load_dotenv(override=False)
except ImportError:
    def load_dotenv(**_): pass  # type: ignore[misc]
    def set_key(*_a, **_kw): pass  # type: ignore[misc]

from jarvis.config import JarvisConfig
from jarvis.orchestrator import JarvisOrchestrator
from jarvis.tools.builtin.youtube_subtitle_tool import YouTubeSubtitleTool
from rag_pipeline import RAGPipeline
from ui_dialogs import URLInputDialog
from ui_styles_improved import STYLESHEET
from ui_gmail_cleaner import GmailCleanerWidget

logger = logging.getLogger(__name__)


class IngestWorker(QThread):
    """Worker thread for ingestion operations."""
    finished = pyqtSignal(object)
    progress = pyqtSignal(str)

    def __init__(self, pipeline, file_paths):
        super().__init__()
        self.pipeline = pipeline
        self.file_paths = file_paths

    def run(self):
        """Run ingestion in background."""
        try:
            self.progress.emit(f"Ingiriendo {len(self.file_paths)} archivo(s)...")
            result = self.pipeline.ingest(self.file_paths, save=True)
            self.finished.emit({"type": "success", "data": result})
        except Exception as e:
            self.finished.emit({"type": "error", "data": str(e)})


class SearchWorker(QThread):
    """Worker thread for search operations."""
    finished = pyqtSignal(object)
    progress = pyqtSignal(str)

    def __init__(self, pipeline, query, mode, params):
        super().__init__()
        self.pipeline = pipeline
        self.query = query
        self.mode = mode
        self.params = params

    def run(self):
        """Run search in background."""
        try:
            if self.mode == "search":
                self.progress.emit("Buscando en archivos...")
                results = self.search_files()
                self.finished.emit({"type": "search", "data": results})
            else:
                self.progress.emit("Generando respuesta con LLM...")
                result = self.pipeline.query(
                    self.query,
                    top_k=self.params['top_k'],
                    context_budget=self.params['context_budget'],
                    max_response_tokens=self.params['max_tokens'],
                    temperature=0.0,
                    use_cache=self.params['use_cache']
                )
                self.finished.emit({"type": "llm", "data": result})
        except Exception as e:
            self.finished.emit({"type": "error", "data": str(e)})

    def search_files(self):
        """Search for keywords in chunks."""
        from pathlib import Path

        def normalize_text(text):
            return ''.join(
                c for c in unicodedata.normalize('NFD', text)
                if unicodedata.category(c) != 'Mn'
            ).lower()

        keywords = [normalize_text(kw) for kw in self.query.strip().split()]
        matches = {}
        extensions_filter = self.params.get('extensions')

        for chunk in self.pipeline.vector_store.chunks:
            # Soporta 'content' y 'text' (estructura plana y nested)
            content = chunk.get('content', chunk.get('text', ''))
            if not content:
                continue

            # Soporta metadata nested y flat
            if 'metadata' in chunk:
                filename = chunk['metadata'].get('filename', 'Unknown')
                filepath = chunk['metadata'].get('filepath', chunk['metadata'].get('file_path', ''))
            else:
                filename = chunk.get('filename', 'Unknown')
                filepath = chunk.get('file_path', '')

            # Apply extension filter
            if extensions_filter:
                file_ext = Path(filepath).suffix.lower() if filepath else ''
                if file_ext not in extensions_filter:
                    continue

            content_normalized = normalize_text(content)
            match_count = sum(1 for kw in keywords if kw in content_normalized)

            if match_count > 0:
                if filename not in matches:
                    matches[filename] = {
                        'filepath': filepath,
                        'occurrences': []
                    }

                snippet_start = max(0, content_normalized.find(keywords[0]) - 50)
                snippet_end = min(len(content), snippet_start + 200)
                snippet = content[snippet_start:snippet_end]

                matches[filename]['occurrences'].append({
                    'snippet': snippet,
                    'match_count': match_count
                })

        return matches


class YouTubeDownloadWorker(QThread):
    """Worker thread for YouTube subtitle downloads."""
    finished = pyqtSignal(object)
    progress = pyqtSignal(str)

    def __init__(self, url, output_dir):
        super().__init__()
        self.url = url
        self.output_dir = output_dir
        self.youtube_tool = YouTubeSubtitleTool()

    def run(self):
        """Download subtitle in background."""
        try:
            self.progress.emit(f"Descargando subtítulos en español de {self.url}...")
            result = self.youtube_tool.execute(
                url=self.url,
                output_dir=self.output_dir
            )

            if result.success:
                self.finished.emit({"type": "success", "data": result.data})
            else:
                self.finished.emit({"type": "error", "data": result.error})
        except Exception as e:
            self.finished.emit({"type": "error", "data": str(e)})


class VoiceInputWorker(QThread):
    """Worker thread for voice input recording and transcription."""
    finished = pyqtSignal(object)
    progress = pyqtSignal(str)
    recording_stopped = pyqtSignal()

    def __init__(self, jarvis):
        super().__init__()
        self.jarvis = jarvis
        self.should_stop = False
        self.audio_data = None
        self.sample_rate = 16000

    def stop_recording(self):
        """Signal to stop recording early."""
        self.should_stop = True

    def run(self):
        """Record and transcribe voice input."""
        try:
            import sounddevice as sd
            import numpy as np

            self.progress.emit("🎤 Escuchando... Habla ahora (10s max, click 🔴 para parar)")

            # Initialize voice input
            self.jarvis._init_voice_input()

            duration = 10
            self.sample_rate = 16000

            # Start recording with callback to check stop signal
            self.progress.emit("📹 Grabando...")

            # Record with ability to stop early
            recording = sd.rec(
                int(duration * self.sample_rate),
                samplerate=self.sample_rate,
                channels=1,
                dtype=np.float32
            )

            # Check every 0.1 seconds if we should stop
            for i in range(int(duration * 10)):
                sd.sleep(100)  # 100ms
                if self.should_stop:
                    sd.stop()
                    # Trim to actual recorded length
                    actual_frames = int((i / 10) * self.sample_rate)
                    recording = recording[:actual_frames]
                    self.progress.emit("⏹️ Grabación detenida")
                    break

            sd.wait()  # Wait for recording to finish

            if not self.should_stop and recording is not None:
                self.progress.emit("✨ Transcribiendo audio...")

            # Transcribe the audio
            if recording is not None and len(recording) > 0:
                transcription = self.jarvis.voice_input.transcribe_audio_data(
                    recording.flatten(),
                    self.sample_rate
                )

                if transcription and transcription.strip():
                    self.finished.emit({"type": "success", "text": transcription})
                else:
                    self.finished.emit({"type": "empty", "text": ""})
            else:
                self.finished.emit({"type": "empty", "text": ""})

        except ImportError:
            self.finished.emit({"type": "error", "text": "sounddevice no instalado"})
        except Exception as e:
            self.finished.emit({"type": "error", "text": str(e)})


class JarvisQueryWorker(QThread):
    """Worker thread for JARVIS queries (non-blocking UI)."""
    finished = pyqtSignal(object)
    progress = pyqtSignal(str)

    def __init__(self, jarvis, query):
        super().__init__()
        self.jarvis = jarvis
        self.query = query

    def run(self):
        """Execute JARVIS query in background."""
        try:
            logger.debug("JarvisQueryWorker: Starting query: %s", self.query)
            self.progress.emit("🤖 Procesando consulta...")
            response = self.jarvis.process_query(self.query)
            logger.debug("JarvisQueryWorker: Query completed. Success: %s", response.get('success'))
            logger.debug("JarvisQueryWorker: Response keys: %s", list(response.keys()))
            self.finished.emit({"type": "success", "data": response})
            logger.debug("JarvisQueryWorker: Emitted finished signal")
        except Exception as e:
            logger.debug("JarvisQueryWorker ERROR: %s", e)
            import traceback
            traceback.print_exc()
            self.finished.emit({"type": "error", "data": str(e)})


_ENV_FILE = Path(__file__).parent / ".env"

_PROVIDERS = {
    "ollama":    {"label": "Ollama (local, gratis)",    "key_env": None,               "default_model": "llama3.2:3b"},
    "anthropic": {"label": "Anthropic (Claude)",        "key_env": "ANTHROPIC_API_KEY", "default_model": "claude-haiku-4-5-20251001"},
    "openai":    {"label": "OpenAI (GPT)",              "key_env": "OPENAI_API_KEY",    "default_model": "gpt-4o-mini"},
    "groq":      {"label": "Groq (ultra-rápido)",       "key_env": "GROQ_API_KEY",      "default_model": "llama-3.3-70b-versatile"},
}


def _needs_first_run_setup() -> bool:
    """Return True if no .env exists yet (first run on this machine)."""
    return not _ENV_FILE.exists()


class ApiKeyTestWorker(QThread):
    """Test LLM provider connection in background."""
    result = pyqtSignal(bool, str)

    def __init__(self, provider, api_key, model):
        super().__init__()
        self.provider = provider
        self.api_key = api_key
        self.model = model

    def run(self):
        try:
            import requests as _req
            if self.provider == "ollama":
                r = _req.get("http://localhost:11434/api/tags", timeout=5)
                ok = r.status_code == 200
                msg = "Ollama corriendo ✓" if ok else f"Ollama no responde (status {r.status_code})"
            elif self.provider == "anthropic":
                import anthropic as _ant
                client = _ant.Anthropic(api_key=self.api_key)
                client.messages.create(model=self.model, max_tokens=8,
                                       messages=[{"role": "user", "content": "hi"}])
                ok, msg = True, "Anthropic conectado ✓"
            elif self.provider == "openai":
                import openai as _oai
                client = _oai.OpenAI(api_key=self.api_key)
                client.chat.completions.create(model=self.model, max_tokens=8,
                                               messages=[{"role": "user", "content": "hi"}])
                ok, msg = True, "OpenAI conectado ✓"
            elif self.provider == "groq":
                import groq as _groq
                client = _groq.Groq(api_key=self.api_key)
                client.chat.completions.create(model=self.model, max_tokens=8,
                                               messages=[{"role": "user", "content": "hi"}])
                ok, msg = True, "Groq conectado ✓"
            else:
                ok, msg = False, f"Proveedor desconocido: {self.provider}"
        except Exception as exc:
            ok, msg = False, str(exc)
        self.result.emit(ok, msg)


class ApiKeySetupWindow(QMainWindow):
    """First-run wizard to configure the LLM provider and API keys."""

    setup_complete = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setWindowTitle("RAG - Configuración inicial")
        self.setFixedSize(560, 480)
        self._test_worker = None

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(35, 30, 35, 25)
        layout.setSpacing(14)

        # Title
        title = QLabel("Bienvenido a RAG")
        title.setFont(QFont("Arial", 16, QFont.Weight.Bold))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        sub = QLabel("Elige el proveedor de LLM y configura tu API key para empezar.")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub.setWordWrap(True)
        layout.addWidget(sub)

        # Provider
        prov_row = QHBoxLayout()
        prov_row.addWidget(QLabel("Proveedor:"))
        self.prov_combo = QComboBox()
        for key, info in _PROVIDERS.items():
            self.prov_combo.addItem(info["label"], userData=key)
        self.prov_combo.currentIndexChanged.connect(self._on_provider_changed)
        prov_row.addWidget(self.prov_combo, 1)
        layout.addLayout(prov_row)

        # API key
        self.key_group = QGroupBox("API Key")
        key_layout = QHBoxLayout()
        self.key_input = QLineEdit()
        self.key_input.setPlaceholderText("sk-...")
        self.key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.key_input.setFont(QFont("Consolas", 10))
        key_layout.addWidget(self.key_input)
        self.show_key_btn = QPushButton("👁")
        self.show_key_btn.setFixedWidth(34)
        self.show_key_btn.setCheckable(True)
        self.show_key_btn.toggled.connect(
            lambda on: self.key_input.setEchoMode(
                QLineEdit.EchoMode.Normal if on else QLineEdit.EchoMode.Password
            )
        )
        key_layout.addWidget(self.show_key_btn)
        self.key_group.setLayout(key_layout)
        layout.addWidget(self.key_group)

        # Model
        model_row = QHBoxLayout()
        model_row.addWidget(QLabel("Modelo:"))
        self.model_input = QLineEdit()
        self.model_input.setFont(QFont("Consolas", 10))
        model_row.addWidget(self.model_input, 1)
        layout.addLayout(model_row)

        # Test connection
        test_row = QHBoxLayout()
        self.test_btn = QPushButton("🔌 Probar conexión")
        self.test_btn.clicked.connect(self._test_connection)
        test_row.addWidget(self.test_btn)
        self.test_label = QLabel("")
        self.test_label.setWordWrap(True)
        test_row.addWidget(self.test_label, 1)
        layout.addLayout(test_row)

        layout.addStretch()

        # Save button
        self.save_btn = QPushButton("Guardar y abrir la aplicación →")
        self.save_btn.setFixedHeight(40)
        self.save_btn.setFont(QFont("Arial", 11, QFont.Weight.Bold))
        self.save_btn.setStyleSheet(
            "QPushButton { background:#0078d4; color:white; border:none; border-radius:6px; }"
            "QPushButton:hover { background:#106ebe; }"
        )
        self.save_btn.clicked.connect(self._save_and_continue)
        layout.addWidget(self.save_btn)

        skip = QLabel('<a href="#">Saltar (configurar más tarde)</a>')
        skip.setAlignment(Qt.AlignmentFlag.AlignCenter)
        skip.setOpenExternalLinks(False)
        skip.linkActivated.connect(self._skip)
        layout.addWidget(skip)

        self._on_provider_changed(0)

    def _current_provider(self):
        return self.prov_combo.currentData()

    def _on_provider_changed(self, _idx):
        key = self._current_provider()
        needs_key = _PROVIDERS[key]["key_env"] is not None
        self.key_group.setVisible(needs_key)
        self.model_input.setText(_PROVIDERS[key]["default_model"])
        # Pre-fill from env if already set
        env_var = _PROVIDERS[key]["key_env"]
        if env_var:
            self.key_input.setText(os.environ.get(env_var, ""))
        self.test_label.setText("")

    def _test_connection(self):
        self.test_btn.setEnabled(False)
        self.test_label.setText("Probando...")
        provider = self._current_provider()
        self._test_worker = ApiKeyTestWorker(
            provider, self.key_input.text().strip(), self.model_input.text().strip()
        )
        self._test_worker.result.connect(self._on_test_result)
        self._test_worker.start()

    def _on_test_result(self, ok, msg):
        self.test_btn.setEnabled(True)
        color = "green" if ok else "red"
        self.test_label.setText(f'<span style="color:{color}">{msg}</span>')

    def _save_and_continue(self):
        provider = self._current_provider()
        model = self.model_input.text().strip() or _PROVIDERS[provider]["default_model"]
        api_key = self.key_input.text().strip()

        env_var = _PROVIDERS[provider]["key_env"]
        if env_var and not api_key:
            QMessageBox.warning(self, "Falta la API Key",
                                f"Introduce tu {env_var} para continuar.")
            return

        # Write .env
        _ENV_FILE.write_text(
            f"JARVIS_LLM_PROVIDER={provider}\n"
            f"LLM_MODEL={model}\n"
            + (f"{env_var}={api_key}\n" if env_var else ""),
            encoding="utf-8",
        )
        load_dotenv(_ENV_FILE, override=True)
        self.close()
        self.setup_complete.emit()

    def _skip(self):
        if not _ENV_FILE.exists():
            _ENV_FILE.write_text("JARVIS_LLM_PROVIDER=ollama\nLLM_MODEL=llama3.2:3b\n",
                                 encoding="utf-8")
            load_dotenv(_ENV_FILE, override=True)
        self.close()
        self.setup_complete.emit()


class SetupWorker(QThread):
    """Background thread that installs missing dependencies one by one."""
    progress = pyqtSignal(str)
    finished = pyqtSignal(bool)

    def __init__(self, packages):
        super().__init__()
        self.packages = packages

    def run(self):
        try:
            for i, pkg in enumerate(self.packages, 1):
                self.progress.emit(f"[{i}/{len(self.packages)}] Instalando {pkg}...")
                subprocess.check_call(
                    [sys.executable, "-m", "pip", "install", pkg],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            self.finished.emit(True)
        except subprocess.CalledProcessError as e:
            self.progress.emit(f"Error: {e}")
            self.finished.emit(False)


class SetupWindow(QMainWindow):
    """First-run window shown while dependencies install in background."""

    def __init__(self, packages):
        super().__init__()
        self.packages = packages
        self.setWindowTitle("RAG - Configuración inicial")
        self.setFixedSize(520, 340)

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(30, 30, 30, 20)
        layout.setSpacing(12)

        title = QLabel("Instalando dependencias por primera vez...")
        title.setFont(QFont("Arial", 13, QFont.Weight.Bold))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        self.status = QLabel("Preparando...")
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.status)

        self.bar = QProgressBar()
        self.bar.setMinimum(0)
        self.bar.setMaximum(0)  # indeterminate while installing
        layout.addWidget(self.bar)

        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setFont(QFont("Consolas", 9))
        layout.addWidget(self.log)

        note = QLabel("La aplicación se reiniciará automáticamente al terminar.")
        note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        note.setStyleSheet("color: gray; font-size: 10px;")
        layout.addWidget(note)

        self._worker = SetupWorker(packages)
        self._worker.progress.connect(self._on_progress)
        self._worker.finished.connect(self._on_finished)
        self._worker.start()

    def _on_progress(self, msg):
        self.status.setText(msg)
        self.log.append(msg)

    def _on_finished(self, success):
        if success:
            self.status.setText("¡Listo! Reiniciando la aplicación...")
            self.bar.setMaximum(1)
            self.bar.setValue(1)
            self.log.append("\n¡Instalación completada!")
            os.execv(sys.executable, [sys.executable] + sys.argv)
        else:
            self.status.setText("Error durante la instalación (ver log).")
            self.bar.setMaximum(1)
            self.bar.setValue(0)
            self.log.append("\nInstala manualmente:  pip install -r requirements_minimal.txt")


class FileButton(QPushButton):
    """Custom button for opening files."""
    def __init__(self, filepath, parent=None):
        super().__init__("📂 Abrir", parent)
        self.filepath = filepath
        self.setMaximumWidth(100)
        self.setStyleSheet("""
            QPushButton {
                background-color: #0078d4;
                color: white;
                border: none;
                padding: 5px 10px;
                border-radius: 3px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #106ebe;
            }
            QPushButton:pressed {
                background-color: #005a9e;
            }
        """)
        self.clicked.connect(self.open_file)

    def open_file(self):
        """Open file with default application."""
        try:
            if sys.platform == 'win32':
                os.startfile(self.filepath)
            elif sys.platform == 'darwin':
                subprocess.run(['open', self.filepath])
            else:
                subprocess.run(['xdg-open', self.filepath])
        except Exception as e:
            QMessageBox.warning(None, "Error", f"Error al abrir archivo: {e}")


class RAGDesktopApp(QMainWindow):
    """Main desktop application window."""

    def __init__(self):
        super().__init__()
        self.pipeline = RAGPipeline()
        self.worker = None
        self.ingest_worker = None
        self.temp_web_files = []  # Track temporary web files

        # Initialize JARVIS (Phase 1.3)
        self.jarvis = JarvisOrchestrator(JarvisConfig())

        self.init_ui()

        # Load ingested files list on startup
        self.refresh_ingested_files()

    def init_ui(self):
        """Initialize user interface."""
        self.setWindowTitle("RAG System - Desktop Full")
        self.setGeometry(100, 100, 1400, 900)

        # Modern Professional Dark Theme - Improved
        self.setStyleSheet(STYLESHEET)

        # Central widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)

        # Header (simplificado)
        header = QLabel("RAG")
        header.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        header.setStyleSheet("color: #e9ecef; padding: 8px 0;")  # Blanco/gris claro
        header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        main_layout.addWidget(header)

        # Stats
        self.stats_label = QLabel()
        self.update_stats()
        self.stats_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        main_layout.addWidget(self.stats_label)

        # Tab widget for different sections (reorganized)
        self.tabs = QTabWidget()
        self.tabs.addTab(self.create_search_ingest_tab(), "🔍 Búsqueda e Ingesta")
        self.tabs.addTab(self.create_youtube_tab(), "📺 YouTube Downloader")
        self.tabs.addTab(self.create_gmail_cleaner_tab(), "📧 Gmail Cleaner")
        self.tabs.addTab(self.create_config_manage_tab(), "⚙️ Configuración y Gestión")
        self.tabs.addTab(self.create_jarvis_tab(), "🤖 JARVIS")
        main_layout.addWidget(self.tabs)

    def create_search_ingest_tab(self):
        """Create combined search and ingest tab."""
        tab = QWidget()
        main_layout = QVBoxLayout(tab)

        # Use splitter for side-by-side layout
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # LEFT: Search section
        search_widget = QWidget()
        search_layout = QVBoxLayout(search_widget)

        # Search header
        search_header = QLabel("🔍 Búsqueda")
        search_header.setFont(QFont("Arial", 12, QFont.Weight.Bold))
        search_layout.addWidget(search_header)

        # Search input
        search_input_layout = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Escribe tu pregunta o término de búsqueda...")
        self.search_input.setFont(QFont("Arial", 11))
        self.search_input.setFixedHeight(36)
        self.search_input.setStyleSheet("""
            QLineEdit {
                border: 2px solid #ccc;
                border-radius: 4px;
                padding: 0px 10px;
                background-color: white;
                color: #212529;
            }
            QLineEdit:focus {
                border-color: #0078d4;
            }
            QLineEdit::placeholder {
                color: #6c757d;
            }
        """)
        self.search_input.returnPressed.connect(self.perform_search)
        search_input_layout.addWidget(self.search_input)

        self.search_btn = QPushButton("🔍 Buscar")
        self.search_btn.setFont(QFont("Arial", 10, QFont.Weight.Bold))
        self.search_btn.setFixedHeight(36)
        self.search_btn.setFixedWidth(100)
        self.search_btn.clicked.connect(self.perform_search)
        self.search_btn.setStyleSheet("""
            QPushButton {
                background-color: #0078d4;
                color: white;
                border: none;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #106ebe;
            }
            QPushButton:pressed {
                background-color: #005a9e;
            }
        """)
        search_input_layout.addWidget(self.search_btn)
        search_layout.addLayout(search_input_layout)

        # Mode selection (compact)
        mode_layout = QHBoxLayout()
        mode_layout.addWidget(QLabel("Modo:"))
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["🔍 Búsqueda", "💬 LLM"])
        self.mode_combo.setFont(QFont("Arial", 9))
        self.mode_combo.setMinimumWidth(120)
        self.mode_combo.currentIndexChanged.connect(self.toggle_llm_options)
        mode_layout.addWidget(self.mode_combo)

        self.cache_check = QCheckBox("Cache")
        self.cache_check.setChecked(True)
        self.cache_check.setFont(QFont("Arial", 9))
        mode_layout.addWidget(self.cache_check)

        # File type filter
        mode_layout.addWidget(QLabel("Tipo:"))
        self.file_type_combo = QComboBox()
        self.file_type_combo.addItems([
            "📄 Todos",
            "📝 Documentos",
            "💻 Código",
            "⚙️ Config"
        ])
        self.file_type_combo.setFont(QFont("Arial", 9))
        self.file_type_combo.setMinimumWidth(130)
        self.file_type_combo.setToolTip(
            "Todos: Todos los archivos\n"
            "Documentos: .md, .txt, .pdf, .docx, .html\n"
            "Código: .py, .js, .ts, .jsx, .tsx, .java, .cpp, .c, .cs, .go\n"
            "Config: .json, .yaml, .yml, .xml, .toml, .ini"
        )
        mode_layout.addWidget(self.file_type_combo)

        mode_layout.addStretch()
        search_layout.addLayout(mode_layout)

        # Mode description
        self.mode_description = QLabel()
        self.mode_description.setFont(QFont("Arial", 8))
        self.mode_description.setStyleSheet("color: #6c757d; padding: 2px 0; font-style: italic;")
        self.mode_description.setWordWrap(True)
        self.update_mode_description()
        search_layout.addWidget(self.mode_description)

        # LLM Options (compact)
        self.llm_options = QGroupBox("Opciones LLM")
        llm_layout = QHBoxLayout()
        llm_layout.addWidget(QLabel("K:"))
        self.topk_spin = QSpinBox()
        self.topk_spin.setRange(1, 10)
        self.topk_spin.setValue(3)
        self.topk_spin.setFixedWidth(50)
        llm_layout.addWidget(self.topk_spin)

        llm_layout.addWidget(QLabel("Ctx:"))
        self.context_spin = QSpinBox()
        self.context_spin.setRange(500, 2000)
        self.context_spin.setSingleStep(100)
        self.context_spin.setValue(1000)
        self.context_spin.setFixedWidth(70)
        llm_layout.addWidget(self.context_spin)

        llm_layout.addWidget(QLabel("Tkns:"))
        self.max_tokens_spin = QSpinBox()
        self.max_tokens_spin.setRange(100, 1000)
        self.max_tokens_spin.setSingleStep(50)
        self.max_tokens_spin.setValue(300)
        self.max_tokens_spin.setFixedWidth(70)
        llm_layout.addWidget(self.max_tokens_spin)
        llm_layout.addStretch()

        self.llm_options.setLayout(llm_layout)
        self.llm_options.setVisible(False)
        search_layout.addWidget(self.llm_options)

        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setRange(0, 0)
        search_layout.addWidget(self.progress_bar)

        # Results area
        self.results_scroll = QScrollArea()
        self.results_scroll.setWidgetResizable(True)
        self.results_widget = QWidget()
        self.results_layout = QVBoxLayout(self.results_widget)
        self.results_scroll.setWidget(self.results_widget)
        search_layout.addWidget(self.results_scroll)

        splitter.addWidget(search_widget)

        # RIGHT: Ingest section
        ingest_widget = QWidget()
        ingest_layout = QVBoxLayout(ingest_widget)

        # Ingest header
        ingest_header = QLabel("📥 Ingesta")
        ingest_header.setFont(QFont("Arial", 12, QFont.Weight.Bold))
        ingest_layout.addWidget(ingest_header)

        instructions = QLabel("Formatos: TXT, MD, PDF, HTML, JSON, Python, JS, CSS, YAML...")
        instructions.setStyleSheet("color: #666; font-size: 9pt;")
        ingest_layout.addWidget(instructions)

        # File list
        self.file_list = QListWidget()
        ingest_layout.addWidget(self.file_list)

        # Compact button layout
        btn_layout = QHBoxLayout()

        add_files_btn = QPushButton("📄 Archivos")
        add_files_btn.setFixedHeight(32)
        add_files_btn.setStyleSheet("""
            QPushButton {
                background-color: #6c757d;
                color: white;
                border: none;
                padding: 4px 8px;
                border-radius: 4px;
                font-size: 9pt;
            }
            QPushButton:hover {
                background-color: #5a6268;
            }
        """)
        add_files_btn.clicked.connect(self.add_files)
        btn_layout.addWidget(add_files_btn)

        add_folder_btn = QPushButton("📁 Carpeta")
        add_folder_btn.setFixedHeight(32)
        add_folder_btn.setStyleSheet("""
            QPushButton {
                background-color: #6c757d;
                color: white;
                border: none;
                padding: 4px 8px;
                border-radius: 4px;
                font-size: 9pt;
            }
            QPushButton:hover {
                background-color: #5a6268;
            }
        """)
        add_folder_btn.clicked.connect(self.add_folder)
        btn_layout.addWidget(add_folder_btn)

        add_url_btn = QPushButton("🌐 URL")
        add_url_btn.setFixedHeight(32)
        add_url_btn.setStyleSheet("""
            QPushButton {
                background-color: #17a2b8;
                color: white;
                border: none;
                padding: 4px 8px;
                border-radius: 4px;
                font-size: 9pt;
            }
            QPushButton:hover {
                background-color: #138496;
            }
        """)
        add_url_btn.clicked.connect(self.add_url)
        btn_layout.addWidget(add_url_btn)

        clear_list_btn = QPushButton("✕")
        clear_list_btn.setFixedSize(32, 32)
        clear_list_btn.setStyleSheet("""
            QPushButton {
                background-color: #6c757d;
                color: white;
                border: none;
                border-radius: 4px;
                font-weight: bold;
                font-size: 10pt;
            }
            QPushButton:hover {
                background-color: #dc3545;
            }
        """)
        clear_list_btn.clicked.connect(self.clear_file_list)
        btn_layout.addWidget(clear_list_btn)

        ingest_layout.addLayout(btn_layout)

        # Ingest button
        self.ingest_btn = QPushButton("🚀 Ingerir Archivos")
        self.ingest_btn.setFont(QFont("Arial", 10, QFont.Weight.Bold))
        self.ingest_btn.setFixedHeight(40)
        self.ingest_btn.clicked.connect(self.perform_ingest)
        self.ingest_btn.setStyleSheet("""
            QPushButton {
                background-color: #28a745;
                color: white;
                border: none;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #218838;
            }
            QPushButton:pressed {
                background-color: #1e7e34;
            }
        """)
        ingest_layout.addWidget(self.ingest_btn)

        # Ingest progress
        self.ingest_progress = QProgressBar()
        self.ingest_progress.setVisible(False)
        self.ingest_progress.setRange(0, 0)
        ingest_layout.addWidget(self.ingest_progress)

        # Separator
        separator = QLabel()
        separator.setFixedHeight(20)
        ingest_layout.addWidget(separator)

        # Ingested files section
        ingested_header = QLabel("📚 Archivos Ingestados")
        ingested_header.setFont(QFont("Arial", 11, QFont.Weight.Bold))
        ingested_header.setStyleSheet("color: #e9ecef;")
        ingest_layout.addWidget(ingested_header)

        # Help text for multi-selection
        help_text = QLabel("💡 Tip: Usa Ctrl+Click para seleccionar múltiples archivos")
        help_text.setFont(QFont("Arial", 8))
        help_text.setStyleSheet("color: #6c757d; font-style: italic; padding: 2px 0;")
        ingest_layout.addWidget(help_text)

        # List of ingested files
        self.ingested_files_list = QListWidget()
        self.ingested_files_list.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)  # Allow Ctrl/Shift selection
        self.ingested_files_list.setMaximumHeight(200)
        self.ingested_files_list.setStyleSheet("""
            QListWidget {
                background-color: #2b2b2b;
                border: 1px solid #495057;
                border-radius: 4px;
                color: #e9ecef;
                font-size: 9pt;
            }
            QListWidget::item {
                padding: 4px;
                border-bottom: 1px solid #495057;
            }
            QListWidget::item:hover {
                background-color: #3d3d3d;
            }
            QListWidget::item:selected {
                background-color: #0078d4;
            }
        """)
        ingest_layout.addWidget(self.ingested_files_list)

        # Buttons for managing ingested files
        manage_layout = QHBoxLayout()

        refresh_ingested_btn = QPushButton("🔄 Actualizar")
        refresh_ingested_btn.setFixedHeight(28)
        refresh_ingested_btn.setStyleSheet("""
            QPushButton {
                background-color: #6c757d;
                color: white;
                border: none;
                padding: 4px 8px;
                border-radius: 4px;
                font-size: 9pt;
            }
            QPushButton:hover {
                background-color: #5a6268;
            }
        """)
        refresh_ingested_btn.clicked.connect(self.refresh_ingested_files)
        manage_layout.addWidget(refresh_ingested_btn)

        manage_layout.addStretch()

        delete_selected_btn = QPushButton("✕ Eliminar")
        delete_selected_btn.setFixedHeight(28)
        delete_selected_btn.setStyleSheet("""
            QPushButton {
                background-color: #dc3545;
                color: white;
                border: none;
                padding: 4px 8px;
                border-radius: 4px;
                font-size: 9pt;
            }
            QPushButton:hover {
                background-color: #c82333;
            }
        """)
        delete_selected_btn.clicked.connect(self.delete_selected_file)
        manage_layout.addWidget(delete_selected_btn)

        # Delete all button
        delete_all_btn = QPushButton("🗑️ Eliminar Todos")
        delete_all_btn.setFixedHeight(28)
        delete_all_btn.setStyleSheet("""
            QPushButton {
                background-color: #bd2130;
                color: white;
                border: none;
                padding: 4px 8px;
                border-radius: 4px;
                font-size: 9pt;
            }
            QPushButton:hover {
                background-color: #a71d2a;
            }
        """)
        delete_all_btn.clicked.connect(self.delete_all_files)
        manage_layout.addWidget(delete_all_btn)

        ingest_layout.addLayout(manage_layout)

        # Spacer to push everything up
        ingest_layout.addStretch()

        splitter.addWidget(ingest_widget)

        # Set splitter proportions (60% search, 40% ingest)
        splitter.setSizes([600, 400])

        main_layout.addWidget(splitter)
        return tab

    def create_search_tab(self):
        """Create search tab."""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # Search input
        search_layout = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Escribe tu pregunta o término de búsqueda...")
        self.search_input.setFont(QFont("Arial", 12))
        self.search_input.setMinimumHeight(40)
        self.search_input.returnPressed.connect(self.perform_search)
        search_layout.addWidget(self.search_input)

        self.search_btn = QPushButton("🔍 Buscar")
        self.search_btn.setFont(QFont("Arial", 10, QFont.Weight.Bold))
        self.search_btn.setFixedHeight(40)
        self.search_btn.setFixedWidth(110)
        self.search_btn.clicked.connect(self.perform_search)
        self.search_btn.setStyleSheet("""
            QPushButton {
                background-color: #0078d4;
                color: white;
                border: none;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #106ebe;
            }
            QPushButton:pressed {
                background-color: #005a9e;
            }
        """)
        search_layout.addWidget(self.search_btn)
        layout.addLayout(search_layout)

        # Mode selection
        mode_layout = QHBoxLayout()
        mode_layout.addWidget(QLabel("Modo:"))
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["🔍 Solo Búsqueda", "💬 Respuesta Completa (LLM)"])
        self.mode_combo.setFont(QFont("Arial", 10))
        self.mode_combo.currentIndexChanged.connect(self.toggle_llm_options)
        mode_layout.addWidget(self.mode_combo)

        self.cache_check = QCheckBox("Cache")
        self.cache_check.setChecked(True)
        mode_layout.addWidget(self.cache_check)
        mode_layout.addStretch()
        layout.addLayout(mode_layout)

        # LLM Options
        self.llm_options = QGroupBox("Opciones LLM")
        llm_layout = QHBoxLayout()

        llm_layout.addWidget(QLabel("Top-K:"))
        self.topk_spin = QSpinBox()
        self.topk_spin.setRange(1, 10)
        self.topk_spin.setValue(3)
        llm_layout.addWidget(self.topk_spin)

        llm_layout.addWidget(QLabel("Context:"))
        self.context_spin = QSpinBox()
        self.context_spin.setRange(500, 2000)
        self.context_spin.setSingleStep(100)
        self.context_spin.setValue(1000)
        llm_layout.addWidget(self.context_spin)

        llm_layout.addWidget(QLabel("Max Tokens:"))
        self.max_tokens_spin = QSpinBox()
        self.max_tokens_spin.setRange(100, 1000)
        self.max_tokens_spin.setSingleStep(50)
        self.max_tokens_spin.setValue(300)
        llm_layout.addWidget(self.max_tokens_spin)

        llm_layout.addStretch()
        self.llm_options.setLayout(llm_layout)
        self.llm_options.setVisible(False)
        layout.addWidget(self.llm_options)

        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setRange(0, 0)
        layout.addWidget(self.progress_bar)

        # Results area
        self.results_scroll = QScrollArea()
        self.results_scroll.setWidgetResizable(True)
        self.results_widget = QWidget()
        self.results_layout = QVBoxLayout(self.results_widget)
        self.results_scroll.setWidget(self.results_widget)
        layout.addWidget(self.results_scroll)

        return tab

    def create_ingest_tab(self):
        """Create ingestion tab."""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # Instructions
        info = QLabel("📥 Ingesta de Documentos")
        info.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        layout.addWidget(info)

        instructions = QLabel(
            "Selecciona archivos o carpetas para ingerir en la base de datos.\n"
            "Formatos soportados: TXT, MD, PDF, HTML, JSON"
        )
        instructions.setStyleSheet("color: #666; padding: 10px;")
        layout.addWidget(instructions)

        # File selection
        file_layout = QHBoxLayout()
        self.file_list = QListWidget()
        file_layout.addWidget(self.file_list)

        btn_layout = QVBoxLayout()
        add_files_btn = QPushButton("[F] Anadir Archivos")
        add_files_btn.clicked.connect(self.add_files)
        btn_layout.addWidget(add_files_btn)

        add_folder_btn = QPushButton("[D] Anadir Carpeta")
        add_folder_btn.clicked.connect(self.add_folder)
        btn_layout.addWidget(add_folder_btn)

        add_url_btn = QPushButton("[W] Anadir URL")
        add_url_btn.setStyleSheet("""
            QPushButton {
                background-color: #17a2b8;
                color: white;
                border: none;
                padding: 5px;
                border-radius: 3px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #138496;
            }
        """)
        add_url_btn.clicked.connect(self.add_url)
        btn_layout.addWidget(add_url_btn)

        clear_list_btn = QPushButton("[X] Limpiar Lista")
        clear_list_btn.clicked.connect(self.clear_file_list)
        btn_layout.addWidget(clear_list_btn)

        btn_layout.addStretch()
        file_layout.addLayout(btn_layout)
        layout.addLayout(file_layout)

        # Ingest button
        self.ingest_btn = QPushButton("🚀 Ingerir Archivos")
        self.ingest_btn.setFont(QFont("Arial", 12, QFont.Weight.Bold))
        self.ingest_btn.setMinimumHeight(50)
        self.ingest_btn.clicked.connect(self.perform_ingest)
        self.ingest_btn.setStyleSheet("""
            QPushButton {
                background-color: #28a745;
                color: white;
                border: none;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #218838;
            }
        """)
        layout.addWidget(self.ingest_btn)

        # Ingest progress
        self.ingest_progress = QProgressBar()
        self.ingest_progress.setVisible(False)
        self.ingest_progress.setRange(0, 0)
        layout.addWidget(self.ingest_progress)

        # Ingest results
        self.ingest_results = QTextEdit()
        self.ingest_results.setReadOnly(True)
        self.ingest_results.setMaximumHeight(200)
        layout.addWidget(self.ingest_results)

        layout.addStretch()
        return tab

    def create_manage_tab(self):
        """Create database management tab."""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # Info
        info = QLabel("⚙️ Gestión de Base de Datos")
        info.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        layout.addWidget(info)

        # Stats display
        stats_group = QGroupBox("Estadísticas Actuales")
        stats_layout = QVBoxLayout()
        self.detailed_stats = QTextEdit()
        self.detailed_stats.setReadOnly(True)
        self.detailed_stats.setMaximumHeight(150)
        stats_layout.addWidget(self.detailed_stats)

        refresh_btn = QPushButton("🔄 Actualizar Estadísticas")
        refresh_btn.clicked.connect(self.update_detailed_stats)
        stats_layout.addWidget(refresh_btn)

        stats_group.setLayout(stats_layout)
        layout.addWidget(stats_group)

        # Database operations
        ops_group = QGroupBox("Operaciones")
        ops_layout = QVBoxLayout()

        clear_btn = QPushButton("🗑️ Limpiar Base de Datos")
        clear_btn.setStyleSheet("""
            QPushButton {
                background-color: #dc3545;
                color: white;
                border: none;
                padding: 10px;
                border-radius: 5px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #c82333;
            }
        """)
        clear_btn.clicked.connect(self.clear_database)
        ops_layout.addWidget(clear_btn)

        export_btn = QPushButton("💾 Exportar Estadísticas")
        export_btn.clicked.connect(self.export_stats)
        ops_layout.addWidget(export_btn)

        ops_group.setLayout(ops_layout)
        layout.addWidget(ops_group)

        # Chunks viewer
        chunks_group = QGroupBox("Explorador de Chunks")
        chunks_layout = QVBoxLayout()

        self.chunks_list = QListWidget()
        self.chunks_list.itemClicked.connect(self.show_chunk_content)
        chunks_layout.addWidget(self.chunks_list)

        load_chunks_btn = QPushButton("📋 Cargar Chunks")
        load_chunks_btn.clicked.connect(self.load_chunks)
        chunks_layout.addWidget(load_chunks_btn)

        chunks_group.setLayout(chunks_layout)
        layout.addWidget(chunks_group)

        layout.addStretch()
        self.update_detailed_stats()
        return tab

    def create_config_manage_tab(self):
        """Create combined configuration and management tab."""
        tab = QWidget()
        main_layout = QVBoxLayout(tab)

        # Use splitter for side-by-side layout
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # LEFT: Configuration section
        config_widget = QWidget()
        config_layout = QVBoxLayout(config_widget)

        # Config header
        config_header = QLabel("🔧 Configuración")
        config_header.setFont(QFont("Arial", 12, QFont.Weight.Bold))
        config_layout.addWidget(config_header)

        # Retrieval settings (compact)
        retrieval_group = QGroupBox("Recuperación")
        retrieval_layout = QVBoxLayout()

        self.hybrid_check = QCheckBox("Búsqueda Híbrida (Vector + BM25)")
        self.hybrid_check.setChecked(self.pipeline.use_hybrid)
        self.hybrid_check.setFont(QFont("Arial", 9))
        retrieval_layout.addWidget(self.hybrid_check)

        self.reranker_check = QCheckBox("Reranking con Cross-Encoder")
        self.reranker_check.setChecked(self.pipeline.use_reranker)
        self.reranker_check.setFont(QFont("Arial", 9))
        retrieval_layout.addWidget(self.reranker_check)

        self.expansion_check = QCheckBox("Expansión de Queries")
        self.expansion_check.setChecked(self.pipeline.use_expansion)
        self.expansion_check.setFont(QFont("Arial", 9))
        retrieval_layout.addWidget(self.expansion_check)

        retrieval_group.setLayout(retrieval_layout)
        config_layout.addWidget(retrieval_group)

        # Model info (compact)
        model_group = QGroupBox("Modelos")
        model_layout = QVBoxLayout()

        model_info = QTextEdit()
        model_info.setReadOnly(True)
        model_info.setMaximumHeight(140)
        model_info.setFont(QFont("Consolas", 8))
        model_info.setPlainText(f"""Embedding: {self.pipeline.embedding_model}
LLM Provider: {self.pipeline.llm_provider}
LLM Model: {self.pipeline.llm_model}
Chunk Size: 700 tokens
Chunk Overlap: 70 tokens
Vector Store: FAISS (IndexFlatIP)
Dimensión: 384""")
        model_layout.addWidget(model_info)

        model_group.setLayout(model_layout)
        config_layout.addWidget(model_group)

        # API Keys & Connections
        keys_group = QGroupBox("🔑 Conexiones y API Keys")
        keys_layout = QVBoxLayout()

        provider_env = os.environ.get("JARVIS_LLM_PROVIDER", "ollama")
        key_env_var = _PROVIDERS.get(provider_env, {}).get("key_env")
        key_status = "✓ Configurado" if (not key_env_var or os.environ.get(key_env_var)) else "⚠ Sin API Key"
        current_info = QLabel(f"Proveedor LLM actual: {provider_env}  |  {key_status}")
        current_info.setFont(QFont("Arial", 9))
        keys_layout.addWidget(current_info)

        llm_key_btn = QPushButton("🔌 Cambiar proveedor / API Key")
        llm_key_btn.setFixedHeight(30)
        llm_key_btn.clicked.connect(self._open_api_key_setup)
        keys_layout.addWidget(llm_key_btn)

        google_btn = QPushButton("🔴 Conectar Google (Drive / Calendar / Gmail)")
        google_btn.setFixedHeight(30)
        google_btn.clicked.connect(self._connect_google)
        keys_layout.addWidget(google_btn)

        github_btn = QPushButton("⚫ Conectar GitHub")
        github_btn.setFixedHeight(30)
        github_btn.clicked.connect(self._connect_github)
        keys_layout.addWidget(github_btn)

        keys_group.setLayout(keys_layout)
        config_layout.addWidget(keys_group)

        # Apply button
        apply_btn = QPushButton("✅ Aplicar Configuración")
        apply_btn.setFixedHeight(36)
        apply_btn.setStyleSheet("""
            QPushButton {
                background-color: #28a745;
                color: white;
                border: none;
                border-radius: 5px;
                font-weight: bold;
                font-size: 10pt;
            }
            QPushButton:hover {
                background-color: #218838;
            }
            QPushButton:pressed {
                background-color: #1e7e34;
            }
        """)
        apply_btn.clicked.connect(self.apply_config)
        config_layout.addWidget(apply_btn)

        config_layout.addStretch()
        splitter.addWidget(config_widget)

        # RIGHT: Management section
        manage_widget = QWidget()
        manage_layout = QVBoxLayout(manage_widget)

        # Manage header
        manage_header = QLabel("⚙️ Gestión de BD")
        manage_header.setFont(QFont("Arial", 12, QFont.Weight.Bold))
        manage_layout.addWidget(manage_header)

        # Stats display (compact)
        stats_group = QGroupBox("Estadísticas")
        stats_layout = QVBoxLayout()
        self.detailed_stats = QTextEdit()
        self.detailed_stats.setReadOnly(True)
        self.detailed_stats.setMaximumHeight(120)
        self.detailed_stats.setFont(QFont("Consolas", 8))
        stats_layout.addWidget(self.detailed_stats)

        refresh_btn = QPushButton("🔄 Actualizar")
        refresh_btn.setFixedHeight(30)
        refresh_btn.setStyleSheet("""
            QPushButton {
                background-color: #6c757d;
                color: white;
                border: none;
                border-radius: 4px;
                font-size: 9pt;
            }
            QPushButton:hover {
                background-color: #5a6268;
            }
        """)
        refresh_btn.clicked.connect(self.update_detailed_stats)
        stats_layout.addWidget(refresh_btn)

        stats_group.setLayout(stats_layout)
        manage_layout.addWidget(stats_group)

        # Database operations (compact)
        ops_group = QGroupBox("Operaciones")
        ops_layout = QVBoxLayout()

        clear_btn = QPushButton("🗑️ Limpiar Base de Datos")
        clear_btn.setFixedHeight(34)
        clear_btn.setStyleSheet("""
            QPushButton {
                background-color: #dc3545;
                color: white;
                border: none;
                border-radius: 5px;
                font-weight: bold;
                font-size: 9pt;
            }
            QPushButton:hover {
                background-color: #c82333;
            }
            QPushButton:pressed {
                background-color: #bd2130;
            }
        """)
        clear_btn.clicked.connect(self.clear_database)
        ops_layout.addWidget(clear_btn)

        export_btn = QPushButton("💾 Exportar Estadísticas")
        export_btn.setFixedHeight(34)
        export_btn.setStyleSheet("""
            QPushButton {
                background-color: #17a2b8;
                color: white;
                border: none;
                border-radius: 5px;
                font-weight: bold;
                font-size: 9pt;
            }
            QPushButton:hover {
                background-color: #138496;
            }
            QPushButton:pressed {
                background-color: #117a8b;
            }
        """)
        export_btn.clicked.connect(self.export_stats)
        ops_layout.addWidget(export_btn)

        ops_group.setLayout(ops_layout)
        manage_layout.addWidget(ops_group)

        # Chunks viewer (compact)
        chunks_group = QGroupBox("Explorador de Chunks")
        chunks_layout = QVBoxLayout()

        self.chunks_list = QListWidget()
        self.chunks_list.itemClicked.connect(self.show_chunk_content)
        self.chunks_list.setFont(QFont("Consolas", 8))
        chunks_layout.addWidget(self.chunks_list)

        load_chunks_btn = QPushButton("📋 Cargar Chunks")
        load_chunks_btn.setFixedHeight(30)
        load_chunks_btn.setStyleSheet("""
            QPushButton {
                background-color: #0078d4;
                color: white;
                border: none;
                border-radius: 4px;
                font-size: 9pt;
            }
            QPushButton:hover {
                background-color: #106ebe;
            }
        """)
        load_chunks_btn.clicked.connect(self.load_chunks)
        chunks_layout.addWidget(load_chunks_btn)

        chunks_group.setLayout(chunks_layout)
        manage_layout.addWidget(chunks_group)

        manage_layout.addStretch()
        splitter.addWidget(manage_widget)

        # Set splitter proportions (50% each)
        splitter.setSizes([500, 500])

        main_layout.addWidget(splitter)
        self.update_detailed_stats()
        return tab

    def create_config_tab(self):
        """Create configuration tab."""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        info = QLabel("🔧 Configuración del Sistema")
        info.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        layout.addWidget(info)

        # Retrieval settings
        retrieval_group = QGroupBox("Configuración de Recuperación")
        retrieval_layout = QVBoxLayout()

        self.hybrid_check = QCheckBox("Búsqueda Híbrida (Vector + BM25)")
        self.hybrid_check.setChecked(self.pipeline.use_hybrid)
        retrieval_layout.addWidget(self.hybrid_check)

        self.reranker_check = QCheckBox("Reranking con Cross-Encoder")
        self.reranker_check.setChecked(self.pipeline.use_reranker)
        retrieval_layout.addWidget(self.reranker_check)

        self.expansion_check = QCheckBox("Expansión de Queries")
        self.expansion_check.setChecked(self.pipeline.use_expansion)
        retrieval_layout.addWidget(self.expansion_check)

        retrieval_group.setLayout(retrieval_layout)
        layout.addWidget(retrieval_group)

        # Model info
        model_group = QGroupBox("Información de Modelos")
        model_layout = QVBoxLayout()

        model_info = QTextEdit()
        model_info.setReadOnly(True)
        model_info.setMaximumHeight(200)
        model_info.setPlainText(f"""
Modelo de Embeddings: {self.pipeline.embedding_model}
Proveedor LLM: {self.pipeline.llm_provider}
Modelo LLM: {self.pipeline.llm_model}

Chunk Size: 700 tokens
Chunk Overlap: 70 tokens

Vector Store: FAISS (IndexFlatIP)
Dimensión: 384
        """.strip())
        model_layout.addWidget(model_info)

        model_group.setLayout(model_layout)
        layout.addWidget(model_group)

        # Apply settings button
        apply_btn = QPushButton("✅ Aplicar Configuración")
        apply_btn.setStyleSheet("""
            QPushButton {
                background-color: #28a745;
                color: white;
                border: none;
                padding: 10px;
                border-radius: 5px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #218838;
            }
        """)
        apply_btn.clicked.connect(self.apply_config)
        layout.addWidget(apply_btn)

        layout.addStretch()
        return tab

    def create_jarvis_tab(self):
        """Create JARVIS assistant tab (Phase 1.3) - Simplified."""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # Header (compact, sin emoji, en blanco)
        header = QLabel("JARVIS")
        header.setFont(QFont("Arial", 11, QFont.Weight.Bold))
        header.setStyleSheet("color: #ffffff; padding: 5px 0;")
        layout.addWidget(header)

        # Chat display (sin texto de bienvenida)
        self.jarvis_chat_display = QTextEdit()
        self.jarvis_chat_display.setReadOnly(True)
        self.jarvis_chat_display.setStyleSheet("""
            QTextEdit {
                background-color: #ffffff;
                border: 2px solid #dee2e6;
                border-radius: 6px;
                padding: 12px;
                font-family: 'Segoe UI', Arial, sans-serif;
                font-size: 10pt;
                line-height: 1.5;
                color: #212529;
            }
        """)
        layout.addWidget(self.jarvis_chat_display)

        # Input area
        input_layout = QHBoxLayout()
        self.jarvis_input = QLineEdit()
        self.jarvis_input.setPlaceholderText("Escribe tu comando...")
        self.jarvis_input.setFont(QFont("Arial", 11))
        self.jarvis_input.setFixedHeight(35)
        self.jarvis_input.setStyleSheet("""
            QLineEdit {
                border: 2px solid #ccc;
                border-radius: 4px;
                padding: 0px 10px;
                background-color: white;
                color: #212529;
            }
            QLineEdit:focus {
                border-color: #0078d4;
            }
            QLineEdit::placeholder {
                color: #6c757d;
            }
        """)
        self.jarvis_input.returnPressed.connect(self.send_jarvis_message)
        input_layout.addWidget(self.jarvis_input)

        # Voice input button
        self.voice_btn = QPushButton("🎙")
        self.voice_btn.setMinimumSize(48, 45)
        self.voice_btn.setStyleSheet("""
            QPushButton {
                background-color: #28a745;
                color: white;
                border: none;
                border-radius: 4px;
                font-size: 18pt;
                font-weight: bold;
                padding: 5px;
            }
            QPushButton:hover {
                background-color: #218838;
            }
            QPushButton:pressed {
                background-color: #1e7e34;
            }
        """)
        self.voice_btn.clicked.connect(self.start_voice_input)
        self.voice_btn.setToolTip("Grabar comando de voz (clic para hablar)")
        input_layout.addWidget(self.voice_btn)

        send_btn = QPushButton("Enviar")
        send_btn.setFixedHeight(35)
        send_btn.setMinimumWidth(80)
        send_btn.setStyleSheet("""
            QPushButton {
                background-color: #0078d4;
                color: white;
                border: none;
                padding: 0px 16px;
                border-radius: 4px;
                font-weight: bold;
                font-size: 10pt;
            }
            QPushButton:hover {
                background-color: #106ebe;
            }
            QPushButton:pressed {
                background-color: #005a9e;
            }
        """)
        send_btn.clicked.connect(self.send_jarvis_message)
        input_layout.addWidget(send_btn)

        layout.addLayout(input_layout)
        return tab

    def update_jarvis_stats(self):
        """Update JARVIS stats panel."""
        stats = self.jarvis.get_stats()

        # Extract stats from nested structure
        tool_stats = stats.get('tools', {})
        memory_stats = stats.get('memory', {})
        security_stats = stats.get('security', {})
        rag_stats = stats.get('rag', {})

        tool_count = tool_stats.get('total_tools', 0)
        memory_size = memory_stats.get('messages', 0)
        permission_level = security_stats.get('permission_level', 'UNKNOWN')
        rag_enabled = rag_stats.get('enabled', False)

        stats_text = f"""JARVIS Stats
Tools: {tool_count} disponibles
Memory: {memory_size} mensajes
Security: {permission_level}
RAG: {'Enabled' if rag_enabled else 'Disabled'}"""

        # self.jarvis_stats_panel.setPlainText(stats_text)  # Panel removed

    def send_jarvis_message(self):
        """Process user message through JARVIS (non-blocking)."""
        query = self.jarvis_input.text().strip()
        if not query:
            return

        # Clear input
        self.jarvis_input.clear()

        # Add to chat display
        self.jarvis_chat_display.append(f"\n🧑 Usuario: {query}")
        self.jarvis_chat_display.append("⏳ Procesando...")

        # Scroll to bottom
        self.jarvis_chat_display.verticalScrollBar().setValue(
            self.jarvis_chat_display.verticalScrollBar().maximum()
        )

        # Process query in background thread (non-blocking)
        self.jarvis_query_worker = JarvisQueryWorker(self.jarvis, query)
        self.jarvis_query_worker.progress.connect(self.on_jarvis_query_progress)
        self.jarvis_query_worker.finished.connect(self.on_jarvis_query_finished)
        self.jarvis_query_worker.start()

    def on_jarvis_query_progress(self, message):
        """Handle JARVIS query progress updates."""
        # Could update UI with progress if needed
        pass

    def on_jarvis_query_finished(self, result):
        """Handle JARVIS query completion."""
        logger.debug("on_jarvis_query_finished: Called with result type: %s", result.get('type'))
        if result['type'] == 'error':
            error_msg = str(result['data'])
            self.jarvis_chat_display.append(f"🤖 JARVIS: ❌ {error_msg}\n")
            # Detect missing API key and offer setup wizard
            _api_hints = ("api_key", "api key", "authentication", "401", "invalid_api_key",
                          "AuthenticationError", "ANTHROPIC_API_KEY", "OPENAI_API_KEY",
                          "GROQ_API_KEY", "no está configurado", "no configurado")
            if any(h.lower() in error_msg.lower() for h in _api_hints):
                reply = QMessageBox.question(
                    self, "API Key no configurada",
                    "Parece que falta la API Key del proveedor LLM.\n¿Quieres configurarla ahora?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                )
                if reply == QMessageBox.StandardButton.Yes:
                    self.open_api_key_setup_from_chat()
            else:
                QMessageBox.warning(self, "Error", f"Error al procesar comando: {error_msg}")
        else:
            response = result['data']

            # Check if user choice is required (supports both keys for compatibility)
            if response.get("requires_user_choice") or response.get("needs_user_choice"):
                question = response.get("answer", "¿Qué quieres hacer?")
                options = response.get("options", [])

                logger.debug("app_desktop: Creating choice dialog with %d options", len(options))

                # Display question in chat
                self.jarvis_chat_display.append(f"🤖 JARVIS: {question}\n")

                # Show choice dialog
                from ui_choice_dialog import ChoiceDialog
                dialog = ChoiceDialog(question, options, self)
                logger.debug("app_desktop: Calling dialog.exec()")
                dialog_result = dialog.exec()
                logger.debug("app_desktop: dialog.exec() returned: %s", dialog_result)
                choice = dialog.get_selected_value()

                logger.debug("app_desktop: dialog_result=%s, choice=%s", dialog_result, choice)

                if dialog_result and choice is not None:
                    # Display user selection
                    selected_label = next((opt['label'] for opt in options if opt.get('value') == choice), str(choice))
                    self.jarvis_chat_display.append(f"🧑 Usuario: {selected_label}\n")

                    # Handle user choice (pass previous response as second argument)
                    choice_response = self.jarvis.handle_user_choice(str(choice), response)

                    # Display result
                    if choice_response.get("success"):
                        self.jarvis_chat_display.append(f"🤖 JARVIS: {choice_response.get('answer', 'Sin respuesta')}\n")
                    else:
                        self.jarvis_chat_display.append(f"❌ Error: {choice_response.get('answer', 'Error desconocido')}\n")
                else:
                    self.jarvis_chat_display.append(f"🧑 Usuario: [Cancelado]\n")
            else:
                # Normal response - display answer
                logger.debug("Normal response path - no user choice required")
                answer = response.get('answer', 'Sin respuesta')
                logger.debug("Answer: %s", answer[:100] if len(answer) > 100 else answer)
                logger.debug("Appending to chat display...")
                self.jarvis_chat_display.append(f"🤖 JARVIS: {answer}\n")
                logger.debug("Successfully appended to chat display")

                # Force UI update (sometimes needed in PyQt)
                self.jarvis_chat_display.repaint()
                self.jarvis_chat_display.verticalScrollBar().setValue(
                    self.jarvis_chat_display.verticalScrollBar().maximum()
                )

            # Show tool execution results if any
            if 'tool_results' in response:
                tool_results = response['tool_results']
                results_text = "🔧 Herramientas ejecutadas:\n\n"
                for tool_result in tool_results:
                    results_text += f"• {tool_result.tool_name}\n"
                    results_text += f"  Estado: {'✅ Éxito' if tool_result.success else '❌ Error'}\n"
                    if tool_result.data:
                        results_text += f"  Data: {str(tool_result.data)[:200]}...\n"
                    results_text += "\n"

                # Tool results panel removed
                pass

        # Scroll to bottom
        self.jarvis_chat_display.verticalScrollBar().setValue(
            self.jarvis_chat_display.verticalScrollBar().maximum()
        )

    def start_voice_input(self):
        """Start or stop voice input recording."""
        # Check if already recording
        if hasattr(self, 'voice_worker') and self.voice_worker and self.voice_worker.isRunning():
            # Stop recording
            self.voice_worker.stop_recording()
            self.jarvis_chat_display.append("⏹️ Deteniendo grabación...")
            return

        # Start recording
        self.voice_btn.setText("🔴")
        self.voice_btn.setStyleSheet("""
            QPushButton {
                background-color: #dc3545;
                color: white;
                border: none;
                padding: 8px 15px;
                border-radius: 3px;
                font-size: 16pt;
            }
            QPushButton:hover {
                background-color: #c82333;
            }
        """)

        # Show recording status
        self.jarvis_chat_display.append("\n🎤 Grabando... (Click 🔴 para detener)")

        # Start worker
        self.voice_worker = VoiceInputWorker(self.jarvis)
        self.voice_worker.progress.connect(self.on_voice_progress)
        self.voice_worker.finished.connect(self.on_voice_finished)
        self.voice_worker.start()

    def on_voice_progress(self, message):
        """Handle voice input progress updates."""
        self.jarvis_chat_display.append(message)

    def on_voice_finished(self, result):
        """Handle voice input completion."""
        # Reset button to microphone
        self.voice_btn.setText("🎤")
        self.voice_btn.setStyleSheet("""
            QPushButton {
                background-color: #28a745;
                color: white;
                border: none;
                padding: 8px 15px;
                border-radius: 3px;
                font-size: 16pt;
            }
            QPushButton:hover {
                background-color: #218838;
            }
            QPushButton:pressed {
                background-color: #1e7e34;
            }
        """)

        result_type = result.get('type')
        text = result.get('text', '')

        if result_type == 'success':
            # Show transcription
            self.jarvis_chat_display.append(f"✅ Transcrito: {text}")
            # Set input and trigger send
            self.jarvis_input.setText(text)
            self.send_jarvis_message()

        elif result_type == 'empty':
            self.jarvis_chat_display.append("⚠️ No se detectó audio. Intenta de nuevo.")

        else:  # error
            error_msg = f"❌ Error en transcripción: {text}"
            self.jarvis_chat_display.append(error_msg)
            QMessageBox.warning(self, "Error de Voz", error_msg)

    def clear_jarvis_history(self):
        """Clear JARVIS conversation history."""
        reply = QMessageBox.question(
            self,
            "Confirmar",
            "¿Limpiar historial de conversación?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            self.jarvis.memory.clear_all()
            # self.jarvis_history_list.clear()  # Panel removed
            self.jarvis_chat_display.clear()
            self.jarvis_chat_display.setPlainText("👋 Historial limpiado. ¿En qué puedo ayudarte?")
            # self.jarvis_tool_results.clear()  # Panel removed
            # self.update_jarvis_stats()  # Panel removed

    def toggle_llm_options(self):
        """Show/hide LLM options based on mode."""
        is_llm = "LLM" in self.mode_combo.currentText()
        self.llm_options.setVisible(is_llm)
        self.update_mode_description()

    def update_mode_description(self):
        """Update mode description label."""
        current_mode = self.mode_combo.currentText()
        if "Búsqueda" in current_mode:
            description = "Solo encuentra documentos relevantes (más rápido, sin generar respuesta)"
        else:  # LLM
            description = "Genera respuesta completa usando IA (más lento, respuesta elaborada)"
        self.mode_description.setText(description)

    def add_files(self):
        """Add files to ingestion list (clears previous selection)."""
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Seleccionar Archivos",
            "",
            "Todos los Archivos (*.txt *.md *.pdf *.html *.json *.py *.js *.ts *.java *.cpp *.c *.h *.cs *.go *.rs *.rb *.php *.sh *.yaml *.yml *.xml *.css *.jsx *.tsx);;"
            "Documentación (*.txt *.md *.pdf *.html);;"
            "Programación (*.py *.js *.ts *.java *.cpp *.c *.h *.cs *.go *.rs *.rb *.php);;"
            "Config (*.json *.yaml *.yml *.xml *.sh);;"
            "Web (*.html *.css *.jsx *.tsx)"
        )
        if files:
            self.file_list.clear()  # Clear previous selection
            for file in files:
                self.file_list.addItem(file)

    def add_folder(self):
        """Add all files from folder to ingestion list (clears previous selection)."""
        folder = QFileDialog.getExistingDirectory(self, "Seleccionar Carpeta")
        if folder:
            self.file_list.clear()  # Clear previous selection
            # Supported extensions - expanded to include programming files
            supported_exts = {
                '.txt', '.md', '.pdf', '.html', '.json',  # Docs
                '.py', '.js', '.ts', '.java', '.cpp', '.c', '.h', '.cs', '.go', '.rs', '.rb', '.php',  # Programming
                '.yaml', '.yml', '.xml', '.sh',  # Config
                '.css', '.jsx', '.tsx'  # Web
            }
            for file_path in Path(folder).rglob("*"):
                if file_path.is_file() and file_path.suffix in supported_exts:
                    self.file_list.addItem(str(file_path))

    def add_url(self):
        """Add URL with preview dialog."""
        dialog = URLInputDialog(self)
        if dialog.exec():
            result = dialog.get_result()
            if result and result['success']:
                # Save scraped content to temp file
                temp_file = self.save_web_content(result)
                if temp_file:
                    # Add to list with indicator
                    item_text = f"[WEB] {result['title']} ({result['domain']}) - {temp_file}"
                    self.file_list.addItem(item_text)
                    self.temp_web_files.append(temp_file)

    def create_youtube_tab(self):
        """Create YouTube subtitle downloader tab."""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # Header
        header_label = QLabel("YouTube Subtitle Downloader")
        header_label.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        header_label.setStyleSheet("color: white; padding: 10px;")
        layout.addWidget(header_label)

        # URL Input
        url_group = QGroupBox("URL del Video")
        url_layout = QVBoxLayout()

        self.yt_url_input = QLineEdit()
        self.yt_url_input.setPlaceholderText("https://www.youtube.com/watch?v=...")
        self.yt_url_input.setMinimumHeight(32)
        url_layout.addWidget(self.yt_url_input)

        url_group.setLayout(url_layout)
        layout.addWidget(url_group)

        # Info label (always Spanish)
        info_label = QLabel("ℹ️ Los subtítulos siempre se descargarán en español")
        info_label.setStyleSheet("color: #666; font-style: italic; padding: 10px;")
        layout.addWidget(info_label)

        # Output Directory
        output_group = QGroupBox("Directorio de Salida")
        output_layout = QHBoxLayout()

        self.yt_output_dir = QLineEdit()
        self.yt_output_dir.setPlaceholderText(str(Path.home() / "Documents" / "YouTube_Transcripts"))
        self.yt_output_dir.setReadOnly(True)
        output_layout.addWidget(self.yt_output_dir)

        browse_btn = QPushButton("📁 Examinar")
        browse_btn.setFixedWidth(120)
        browse_btn.clicked.connect(self.browse_youtube_output_dir)
        output_layout.addWidget(browse_btn)

        output_group.setLayout(output_layout)
        layout.addWidget(output_group)

        # Download Button
        download_btn = QPushButton("📥 Descargar Subtítulos")
        download_btn.setMinimumHeight(40)
        download_btn.setFont(QFont("Arial", 11, QFont.Weight.Bold))
        download_btn.clicked.connect(self.download_youtube_subtitle)
        layout.addWidget(download_btn)

        # Progress
        self.yt_progress_label = QLabel("")
        self.yt_progress_label.setStyleSheet("color: #888;")
        layout.addWidget(self.yt_progress_label)

        # Results Display
        results_group = QGroupBox("Resultado")
        results_layout = QVBoxLayout()

        self.yt_results_text = QTextEdit()
        self.yt_results_text.setReadOnly(True)
        self.yt_results_text.setMinimumHeight(200)
        results_layout.addWidget(self.yt_results_text)

        results_group.setLayout(results_layout)
        layout.addWidget(results_group)

        # Auto-ingest checkbox
        self.yt_auto_ingest = QCheckBox("Ingestar automáticamente al RAG después de descargar")
        self.yt_auto_ingest.setChecked(True)
        layout.addWidget(self.yt_auto_ingest)

        layout.addStretch()
        return tab

    def create_gmail_cleaner_tab(self):
        """Create Gmail Cleaner tab."""
        return GmailCleanerWidget(self)

    def browse_youtube_output_dir(self):
        """Browse for YouTube output directory."""
        directory = QFileDialog.getExistingDirectory(
            self,
            "Seleccionar Directorio de Salida",
            str(Path.home() / "Documents")
        )
        if directory:
            self.yt_output_dir.setText(directory)

    def download_youtube_subtitle(self):
        """Download YouTube subtitle."""
        url = self.yt_url_input.text().strip()
        if not url:
            QMessageBox.warning(self, "Error", "Por favor ingresa una URL de YouTube")
            return

        # Get output directory
        output_dir = self.yt_output_dir.text().strip()
        if not output_dir:
            output_dir = None  # Use default

        # Start download worker (language removed, always Spanish)
        self.yt_worker = YouTubeDownloadWorker(url, output_dir)
        self.yt_worker.progress.connect(self.yt_progress_label.setText)
        self.yt_worker.finished.connect(self.youtube_download_finished)
        self.yt_worker.start()

        self.yt_progress_label.setText("⏳ Descargando...")

    def youtube_download_finished(self, result):
        """Handle YouTube download completion."""
        if result['type'] == 'success':
            data = result['data']
            output = f"""✅ Subtítulos descargados exitosamente

📹 Video: {data['video_title']}
🌐 Idioma: {data['language']}
📄 Archivo: {Path(data['file_path']).name}
📍 Ubicación: {data['file_path']}
📏 Tamaño: {data['transcript_length']:,} caracteres
"""
            self.yt_results_text.setPlainText(output)
            self.yt_progress_label.setText("✅ Descarga completada")

            # Auto-ingest if enabled
            if self.yt_auto_ingest.isChecked():
                self.yt_progress_label.setText("📦 Ingiriendo al RAG...")
                try:
                    result = self.pipeline.ingest([data['file_path']], save=True)
                    self.yt_progress_label.setText("✅ Descarga e ingesta completadas")
                    self.update_stats()
                    self.refresh_ingested_files()

                    # Append to output
                    output += f"\n\n📦 Ingesta RAG:\n"
                    output += f"   Chunks creados: {result['total_chunks']}\n"
                    output += f"   Tokens: {result['total_tokens']:,}"
                    self.yt_results_text.setPlainText(output)
                except Exception as e:
                    QMessageBox.warning(self, "Error en Ingesta", f"Error al ingestar: {str(e)}")
                    self.yt_progress_label.setText("⚠️ Descarga OK, error en ingesta")

        else:
            error_msg = f"❌ Error al descargar subtítulos:\n\n{result['data']}"
            self.yt_results_text.setPlainText(error_msg)
            self.yt_progress_label.setText("❌ Error en descarga")
            QMessageBox.critical(self, "Error", result['data'])

    def save_web_content(self, scrape_result):
        """Save scraped web content to temporary file.

        Args:
            scrape_result: Result dictionary from web scraper

        Returns:
            Path to temporary file or None
        """
        try:
            # Create temp file with .web extension
            temp_dir = tempfile.gettempdir()
            domain = scrape_result['domain'].replace('.', '_')
            filename = f"web_{domain}_{int(os.path.getmtime('.') * 1000)}.web"
            temp_path = os.path.join(temp_dir, filename)

            # Write content
            with open(temp_path, 'w', encoding='utf-8') as f:
                f.write(f"TÍTULO: {scrape_result['title']}\n")
                f.write(f"URL: {scrape_result['url']}\n")
                f.write(f"DOMINIO: {scrape_result['domain']}\n")
                f.write(f"{'='*60}\n\n")
                f.write(scrape_result['text'])

            return temp_path
        except Exception as e:
            QMessageBox.warning(self, "Error", f"Error al guardar contenido: {e}")
            return None

    def clear_file_list(self):
        """Clear file list and clean up temp files."""
        self.file_list.clear()
        # Clean up temporary web files
        for temp_file in self.temp_web_files:
            try:
                if os.path.exists(temp_file):
                    os.remove(temp_file)
            except Exception:
                pass
        self.temp_web_files.clear()

    def perform_ingest(self):
        """Perform ingestion of selected files."""
        if self.file_list.count() == 0:
            QMessageBox.warning(self, "Advertencia", "No hay archivos seleccionados para ingerir")
            return

        file_paths = []
        for i in range(self.file_list.count()):
            item_text = self.file_list.item(i).text()
            # Extract path from web items (format: "[WEB] Title (domain) - path")
            if item_text.startswith("[WEB]"):
                # Extract path after last " - "
                path = item_text.split(" - ")[-1]
                file_paths.append(path)
            else:
                file_paths.append(item_text)

        self.ingest_btn.setEnabled(False)
        self.ingest_progress.setVisible(True)

        self.ingest_worker = IngestWorker(self.pipeline, file_paths)
        self.ingest_worker.finished.connect(self.display_ingest_results)
        self.ingest_worker.start()

    def display_ingest_results(self, result):
        """Display ingestion results."""
        self.ingest_progress.setVisible(False)
        self.ingest_btn.setEnabled(True)

        if result['type'] == 'error':
            QMessageBox.critical(self, "Error", f"Error en ingesta: {result['data']}")
        else:
            data = result['data']

            # Build success message
            message = f"✅ Ingesta completada:\n\n"
            message += f"• Chunks creados: {data['chunks']}\n"
            message += f"• Tokens totales: {data['tokens']:,}\n"
            message += f"• Archivos fallidos: {data['failed']}\n"

            if data['failed_files']:
                message += "\nArchivos fallidos:\n"
                for path, error in data['failed_files']:
                    message += f"  - {Path(path).name}: {error}\n"

            self.update_stats()
            self.update_detailed_stats()
            QMessageBox.information(self, "Éxito", message)

    def get_file_extensions_filter(self):
        """Get file extensions based on selected filter."""
        filter_type = self.file_type_combo.currentText()

        if "Todos" in filter_type:
            return None  # No filter
        elif "Documentos" in filter_type:
            return ['.md', '.txt', '.pdf', '.docx', '.html', '.htm', '.rtf']
        elif "Código" in filter_type:
            return ['.py', '.js', '.ts', '.jsx', '.tsx', '.java', '.cpp', '.c', '.h',
                   '.cs', '.go', '.rs', '.rb', '.php', '.sh', '.bash', '.css', '.scss']
        elif "Config" in filter_type:
            return ['.json', '.yaml', '.yml', '.xml', '.toml', '.ini', '.cfg', '.conf']
        return None

    def perform_search(self):
        """Perform search operation."""
        query = self.search_input.text().strip()
        if not query:
            return

        self.clear_results()
        self.search_btn.setEnabled(False)
        self.progress_bar.setVisible(True)

        mode = "search" if "Búsqueda" in self.mode_combo.currentText() else "llm"

        # Get file extensions filter
        extensions = self.get_file_extensions_filter()

        params = {
            'top_k': self.topk_spin.value(),
            'context_budget': self.context_spin.value(),
            'max_tokens': self.max_tokens_spin.value(),
            'use_cache': self.cache_check.isChecked(),
            'extensions': extensions
        }

        self.worker = SearchWorker(self.pipeline, query, mode, params)
        self.worker.finished.connect(self.display_results)
        self.worker.progress.connect(lambda msg: None)
        self.worker.start()

    def display_results(self, result):
        """Display search results."""
        self.progress_bar.setVisible(False)
        self.search_btn.setEnabled(True)

        if result['type'] == 'error':
            error_label = QLabel(f"❌ Error: {result['data']}")
            error_label.setStyleSheet("color: red; font-weight: bold;")
            self.results_layout.addWidget(error_label)
            return

        if result['type'] == 'search':
            self.display_search_results(result['data'])
        else:
            self.display_llm_results(result['data'])

    def display_search_results(self, matches):
        """Display keyword search results."""
        if not matches:
            no_results = QLabel("❌ No se encontraron resultados")
            no_results.setStyleSheet("color: red; font-size: 14px;")
            self.results_layout.addWidget(no_results)
            return

        header = QLabel(f"✅ Encontrado en {len(matches)} archivo(s):")
        header.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        self.results_layout.addWidget(header)

        for filename, data in sorted(matches.items(), key=lambda x: len(x[1]['occurrences']), reverse=True):
            file_frame = QFrame()
            file_frame.setFrameStyle(QFrame.Shape.Box | QFrame.Shadow.Raised)
            file_layout = QVBoxLayout(file_frame)

            file_header = QLabel(f"📄 {filename} ({len(data['occurrences'])} coincidencia(s))")
            file_header.setFont(QFont("Arial", 12, QFont.Weight.Bold))
            file_layout.addWidget(file_header)

            for i, occ in enumerate(data['occurrences'][:3], 1):
                match_layout = QHBoxLayout()

                match_widget = QWidget()
                match_v_layout = QVBoxLayout(match_widget)
                match_v_layout.setContentsMargins(0, 0, 0, 0)

                match_label = QLabel(f"Match {i}:")
                match_label.setFont(QFont("Arial", 10, QFont.Weight.Bold))
                match_v_layout.addWidget(match_label)

                path_label = QLabel(data['filepath'])
                path_label.setFont(QFont("Courier", 8))
                path_label.setStyleSheet("color: #666;")
                path_label.setWordWrap(True)
                match_v_layout.addWidget(path_label)

                snippet = QTextEdit()
                snippet.setPlainText(f"...{occ['snippet']}...")
                snippet.setReadOnly(True)
                snippet.setMaximumHeight(80)
                snippet.setFont(QFont("Courier", 9))
                match_v_layout.addWidget(snippet)

                match_layout.addWidget(match_widget)

                open_btn = FileButton(data['filepath'])
                match_layout.addWidget(open_btn, alignment=Qt.AlignmentFlag.AlignTop)

                file_layout.addLayout(match_layout)

            if len(data['occurrences']) > 3:
                more_label = QLabel(f"...y {len(data['occurrences']) - 3} coincidencia(s) más")
                more_label.setStyleSheet("font-style: italic; color: #666;")
                file_layout.addWidget(more_label)

            self.results_layout.addWidget(file_frame)

        self.results_layout.addStretch()

    def display_llm_results(self, result):
        """Display LLM response."""
        answer_label = QLabel("💬 Respuesta:")
        answer_label.setFont(QFont("Arial", 12, QFont.Weight.Bold))
        self.results_layout.addWidget(answer_label)

        answer_text = QTextEdit()
        answer_text.setPlainText(result['answer'])
        answer_text.setReadOnly(True)
        answer_text.setFont(QFont("Arial", 11))
        answer_text.setMinimumHeight(200)
        self.results_layout.addWidget(answer_text)

        metrics_text = f"""
⚡ Métricas:
• Chunks: {result['chunks_retrieved']} recuperados, {result['chunks_used']} usados
• Tokens: {result['tokens_context']} contexto, {result['tokens_total']} total
• Latencia: {result['latency_ms']/1000:.1f}s
• Cache: {'✅' if result['cached'] else '❌'}
• Método: {result.get('retrieval_method', 'N/A')}
"""
        metrics_label = QLabel(metrics_text)
        metrics_label.setFont(QFont("Courier", 9))
        metrics_label.setStyleSheet("background-color: #f0f0f0; padding: 10px; border-radius: 5px;")
        self.results_layout.addWidget(metrics_label)

        self.results_layout.addStretch()

    def clear_results(self):
        """Clear all results."""
        while self.results_layout.count():
            item = self.results_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def update_stats(self):
        """Update main stats label - shows searchable folders."""
        stats = self.pipeline.stats()

        # Extract unique folders from indexed files
        folders = set()
        if 'files' in stats and stats['files']:
            for file_info in stats['files']:
                file_path = file_info.get('name', '')
                if file_path:
                    from pathlib import Path
                    folder = str(Path(file_path).parent)
                    folders.add(folder)

        folder_count = len(folders)
        if folder_count > 0:
            # Show first 2-3 folders as preview
            folder_list = sorted(list(folders))[:3]
            folder_preview = ", ".join([Path(f).name for f in folder_list])
            if folder_count > 3:
                folder_preview += f" (+{folder_count - 3} más)"
            self.stats_label.setText(f"📁 Carpetas buscables: {folder_preview}")
        else:
            self.stats_label.setText("📁 Sin carpetas indexadas")

    def update_detailed_stats(self):
        """Update detailed statistics."""
        stats = self.pipeline.stats()
        text = f"""
📊 Estadísticas Detalladas:

Total de Chunks: {stats['total_chunks']}
Total de Tokens: {stats['total_tokens']:,}

Archivos indexados: {len(stats.get('files', []))}
"""
        if 'files' in stats and stats['files']:
            text += "\nArchivos:\n"
            for file_info in stats['files'][:10]:  # Mostrar primeros 10
                text += f"  • {file_info.get('name', 'Unknown')}: {file_info.get('chunks', 0)} chunks\n"

        self.detailed_stats.setPlainText(text.strip())

    def refresh_ingested_files(self):
        """Load and display all ingested files from vector store."""
        self.ingested_files_list.clear()
        stats = self.pipeline.stats()
        files = stats.get('files', [])

        for file_info in files:
            filename = file_info.get('name', 'Unknown')
            chunks = file_info.get('chunks', 0)
            item_text = f"📄 {filename} ({chunks} chunks)"
            item = QListWidgetItem(item_text)
            item.setData(Qt.ItemDataRole.UserRole, file_info.get('path'))
            self.ingested_files_list.addItem(item)

    def delete_all_files(self):
        """Delete all files from vector store."""
        if not hasattr(self.pipeline.vector_store, 'chunks') or not self.pipeline.vector_store.chunks:
            QMessageBox.warning(self, "Aviso", "No hay archivos en el índice")
            return

        total_files = len(set(chunk.get('file_path') for chunk in self.pipeline.vector_store.chunks))

        reply = QMessageBox.question(
            self,
            "⚠️ Confirmar Eliminación Total",
            f"¿Estás seguro de que quieres eliminar TODOS los {total_files} archivos del índice?\n\n"
            "Esta acción NO se puede deshacer.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No  # Default to No for safety
        )

        if reply == QMessageBox.StandardButton.Yes:
            try:
                # Clear the vector store completely
                total_chunks = len(self.pipeline.vector_store.chunks)
                self.pipeline.vector_store.clear()
                self.pipeline.vector_store.save()

                # Refresh UI
                self.refresh_ingested_files()
                self.update_stats()
                self.update_detailed_stats()
                self.chunks_list.clear()

                QMessageBox.information(
                    self,
                    "✓ Completado",
                    f"Se eliminaron todos los archivos del índice\n({total_chunks} chunks removidos)"
                )
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Error al eliminar archivos: {str(e)}")

    def delete_selected_file(self):
        """Delete selected file(s) from vector store."""
        selected_items = self.ingested_files_list.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "Aviso", "Selecciona al menos un archivo para eliminar")
            return

        # Prepare confirmation message
        if len(selected_items) == 1:
            filename = selected_items[0].text().split('(')[0].strip()
            confirm_msg = f"¿Eliminar {filename} del índice?"
        else:
            confirm_msg = f"¿Eliminar {len(selected_items)} archivos del índice?"

        reply = QMessageBox.question(
            self,
            "Confirmar",
            confirm_msg,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            total_chunks_removed = 0
            success_count = 0
            errors = []

            for item in selected_items:
                try:
                    filepath = item.data(Qt.ItemDataRole.UserRole)
                    filename = item.text().split('(')[0].strip()
                    logger.debug("delete_selected_file: Attempting to delete: filepath=%s, filename=%s", filepath, filename)

                    # Use the delete_document method from pipeline
                    result = self.pipeline.delete_document(filepath)
                    logger.debug("delete_selected_file: Result: %s", result)

                    if result.get('success', False):
                        success_count += 1
                        total_chunks_removed += result.get('chunks_removed', 0)
                    else:
                        errors.append(f"{filename}: {result.get('error', 'Error desconocido')}")

                except Exception as e:
                    errors.append(f"{filename}: {str(e)}")

            # Refresh the list after deletion
            self.refresh_ingested_files()
            self.update_stats()
            self.update_detailed_stats()
            self.chunks_list.clear()
            self.load_chunks()

            # Show result message
            if errors:
                error_msg = f"Eliminados: {success_count}/{len(selected_items)}\n"
                error_msg += f"Chunks removidos: {total_chunks_removed}\n\n"
                error_msg += "Errores:\n" + "\n".join(errors[:5])  # Show first 5 errors
                QMessageBox.warning(self, "Completado con errores", error_msg)
            else:
                if len(selected_items) == 1:
                    QMessageBox.information(
                        self,
                        "Éxito",
                        f"Archivo eliminado correctamente\n({total_chunks_removed} chunks removidos)"
                    )
                else:
                    QMessageBox.information(
                        self,
                        "Éxito",
                        f"{success_count} archivos eliminados correctamente\n({total_chunks_removed} chunks removidos)"
                    )

    def clear_database(self):
        """Clear the vector database."""
        reply = QMessageBox.question(
            self,
            "Confirmar",
            "¿Estás seguro de que quieres limpiar toda la base de datos?\nEsta acción no se puede deshacer.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            self.pipeline.clear()
            self.update_stats()
            self.update_detailed_stats()
            self.chunks_list.clear()
            self.ingested_files_list.clear()  # Also clear ingested files list
            QMessageBox.information(self, "Éxito", "Base de datos limpiada correctamente")

    def export_stats(self):
        """Export statistics to file."""
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar Estadísticas",
            "rag_stats.txt",
            "Text Files (*.txt)"
        )

        if file_path:
            stats = self.pipeline.stats()
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write("RAG System Statistics\n")
                f.write("====================\n\n")
                f.write(f"Total Chunks: {stats['total_chunks']}\n")
                f.write(f"Total Tokens: {stats['total_tokens']:,}\n")

            QMessageBox.information(self, "Éxito", f"Estadísticas exportadas a {file_path}")

    def load_chunks(self):
        """Load chunks into list."""
        self.chunks_list.clear()
        for i, chunk in enumerate(self.pipeline.vector_store.chunks[:100]):  # Primeros 100
            # Soporta metadata nested y flat
            if 'metadata' in chunk:
                filename = chunk['metadata'].get('filename', 'Unknown')
            else:
                filename = chunk.get('filename', 'Unknown')

            # Soporta 'content' y 'text'
            content = chunk.get('content', chunk.get('text', ''))
            preview = content[:50].replace('\n', ' ')
            self.chunks_list.addItem(f"[{i}] {filename}: {preview}...")

    def show_chunk_content(self, item):
        """Show full chunk content."""
        idx = int(item.text().split(']')[0][1:])
        chunk = self.pipeline.vector_store.chunks[idx]

        # Soporta metadata nested y flat
        if 'metadata' in chunk:
            filename = chunk['metadata'].get('filename', 'Unknown')
            filepath = chunk['metadata'].get('filepath', chunk['metadata'].get('file_path', 'N/A'))
        else:
            filename = chunk.get('filename', 'Unknown')
            filepath = chunk.get('file_path', 'N/A')

        # Soporta 'content' y 'text'
        text_content = chunk.get('content', chunk.get('text', 'Sin contenido'))
        tokens = chunk.get('tokens', 'N/A')

        content = f"""
Archivo: {filename}
Ruta: {filepath}
Tokens: {tokens}

Contenido:
{text_content}
        """.strip()

        QMessageBox.information(self, f"Chunk {idx}", content)

    def apply_config(self):
        """Apply configuration changes."""
        self.pipeline.use_hybrid = self.hybrid_check.isChecked()
        self.pipeline.use_reranker = self.reranker_check.isChecked()
        self.pipeline.use_expansion = self.expansion_check.isChecked()

        QMessageBox.information(self, "Éxito", "Configuración aplicada correctamente")

    def _open_api_key_setup(self):
        """Open the API key setup wizard from the config tab."""
        self._api_setup_win = ApiKeySetupWindow()
        self._api_setup_win.setup_complete.connect(
            lambda: QMessageBox.information(
                self, "API Key guardada",
                "La configuración se guardó en .env. Reinicia la app para aplicarla al LLM."
            )
        )
        self._api_setup_win.show()

    def _connect_google(self):
        """Connect Google using AUTOMATIC OAuth 2.0 flow (like GitHub Desktop)."""
        # Use automatic OAuth flow (no manual setup required)
        try:
            from jarvis.tools.builtin.google_auto_oauth import GoogleAutoOAuth

            QMessageBox.information(
                self,
                "Conectar Google",
                "Se abrirá tu navegador para autorizar JARVIS.\n\n"
                "• Solo necesitas hacer esto UNA VEZ\n"
                "• Acepta los permisos que pide Google\n"
                "• El navegador se cerrará automáticamente\n\n"
                "¡Es todo! No se requiere configuración manual."
            )

            # Get token (opens browser automatically)
            oauth = GoogleAutoOAuth()
            token = oauth.get_token()

            if token:
                QMessageBox.information(
                    self,
                    "✅ Google conectado",
                    "Gmail y Google Drive conectados exitosamente.\n\n"
                    "Ahora puedes usar:\n"
                    "• Buscar y leer emails\n"
                    "• Descargar documentos de Drive para RAG\n\n"
                    "El token se renovará automáticamente."
                )
            else:
                QMessageBox.warning(
                    self,
                    "Autorización cancelada",
                    "No se pudo obtener autorización de Google.\n\n"
                    "¿Cerraste la ventana del navegador?\n\n"
                    "Haz clic en 'Conectar Google' de nuevo para intentarlo."
                )

        except Exception as e:
            QMessageBox.critical(
                self,
                "Error",
                f"Error al conectar con Google:\n\n{str(e)}\n\n"
                "Contacta con soporte técnico."
            )
        return

        # OLD CODE (manual setup) - REMOVED
        config_dir = Path(__file__).parent / 'config'
        gmail_creds = config_dir / 'gmail_credentials.json'
        gdrive_creds = config_dir / 'gdrive_credentials.json'

        if False:  # Disabled - using automatic flow now
            # Need to run setup first - Launch graphical wizard
            result = QMessageBox.question(
                self,
                "Configuración OAuth 2.0 necesaria",
                "Para conectar Google (Gmail + Drive), necesitas configurar OAuth 2.0.\n\n"
                "¿Quieres abrir el asistente de configuración AHORA?\n\n"
                "Te guiará paso a paso (solo 5 minutos).",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )

            if result == QMessageBox.StandardButton.Yes:
                # Launch OAuth wizard
                try:
                    from oauth_wizard_ui import OAuthWizard

                    wizard = OAuthWizard(self)
                    wizard.exec()

                    # After wizard closes, check if credentials now exist
                    if gmail_creds.exists() and gdrive_creds.exists():
                        QMessageBox.information(
                            self,
                            "Configuración completada",
                            "OAuth configurado correctamente.\n\n"
                            "Ahora vamos a autorizar JARVIS con tu cuenta Google..."
                        )
                        # Recursively call this function to continue with OAuth flow
                        self._connect_google()
                    else:
                        QMessageBox.information(
                            self,
                            "Configuración cancelada",
                            "Configuración OAuth no completada.\n\n"
                            "Haz clic en 'Conectar Google' cuando estés listo."
                        )

                except Exception as e:
                    QMessageBox.critical(
                        self,
                        "Error",
                        f"No se pudo abrir el asistente:\n\n{str(e)}\n\n"
                        "Contacta con soporte técnico."
                    )
            return

        # Try to test OAuth connection
        try:
            from jarvis.tools.builtin.gmail_oauth_tool import GmailOAuthTool

            QMessageBox.information(
                self,
                "Conectar Google",
                "Se abrirá el navegador para autorizar JARVIS.\n\n"
                "Acepta los permisos y el token se guardará automáticamente.\n\n"
                "Solo necesitas hacer esto UNA VEZ."
            )

            # Test Gmail connection (this will trigger OAuth flow)
            gmail = GmailOAuthTool()
            result = gmail.execute(operation="list", max_results=1)

            if result.success:
                QMessageBox.information(
                    self,
                    "✅ Google conectado",
                    "Gmail y Google Drive conectados exitosamente.\n\n"
                    "Ahora puedes usar:\n"
                    "• Buscar y leer emails\n"
                    "• Descargar documentos de Drive para RAG\n\n"
                    "El token se renovará automáticamente."
                )
            else:
                QMessageBox.warning(
                    self,
                    "Error de conexión",
                    f"No se pudo conectar con Google:\n\n{result.error}\n\n"
                    "Intenta hacer clic en 'Conectar Google' de nuevo."
                )

        except Exception as e:
            QMessageBox.critical(
                self,
                "Error",
                f"Error al conectar con Google:\n\n{str(e)}\n\n"
                "Intenta configurar OAuth de nuevo desde el botón 'Conectar Google'."
            )

    def _connect_github(self):
        """Connect GitHub using AUTOMATIC OAuth (Device Flow, like GitHub CLI)."""
        try:
            from jarvis.tools.builtin.github_auto_oauth import GitHubAutoOAuth

            oauth = GitHubAutoOAuth()

            # Try to get existing token first
            existing_token = oauth.get_token()

            if isinstance(existing_token, str):
                # Already have valid token - test it
                self._test_github_connection(existing_token)
                return

            # Need authorization - start device flow
            device_info = existing_token  # It's actually device_info dict

            if not device_info or device_info.get('status') != 'pending':
                QMessageBox.critical(
                    self,
                    "Error",
                    "No se pudo iniciar el flujo de autorización de GitHub."
                )
                return

            # Show device code dialog
            self._show_github_device_dialog(oauth, device_info)

        except Exception as e:
            QMessageBox.critical(
                self,
                "Error",
                f"Error al conectar con GitHub:\n\n{str(e)}"
            )

    def _show_github_device_dialog(self, oauth, device_info):
        """Show dialog with GitHub device code."""
        from PyQt6.QtCore import QTimer

        dialog = QWidget(self, Qt.WindowType.Dialog)
        dialog.setWindowTitle("Conectar GitHub")
        dialog.setFixedSize(500, 300)

        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        # Title
        title = QLabel("<h2>Autorizar JARVIS en GitHub</h2>")
        layout.addWidget(title)

        # Instructions
        instructions = QLabel(
            f"Se ha abierto GitHub en tu navegador.\n\n"
            f"Introduce este código cuando te lo pida:"
        )
        layout.addWidget(instructions)

        # Device code (big and copyable)
        code_label = QLabel(f"<h1 style='color: #2ea44f;'>{device_info['user_code']}</h1>")
        code_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        code_label.setStyleSheet("background: #f6f8fa; padding: 15px; border-radius: 5px;")
        layout.addWidget(code_label)

        # Status label
        status_label = QLabel("⏳ Esperando autorización...")
        status_label.setStyleSheet("color: #666; font-style: italic;")
        layout.addWidget(status_label)

        # Progress bar
        progress = QProgressBar()
        progress.setRange(0, 0)  # Indeterminate
        layout.addWidget(progress)

        # Cancel button
        cancel_btn = QPushButton("Cancelar")
        cancel_btn.clicked.connect(dialog.close)
        layout.addWidget(cancel_btn)

        dialog.show()

        # Start polling in background
        attempt = [0]
        max_attempts = device_info['expires_in'] // device_info['interval']

        def poll():
            """Poll for token."""
            attempt[0] += 1

            if attempt[0] > max_attempts:
                dialog.close()
                QMessageBox.warning(
                    self,
                    "Tiempo agotado",
                    "No se recibió autorización a tiempo.\n\n"
                    "Haz clic en 'Conectar GitHub' de nuevo para intentarlo."
                )
                return

            status_label.setText(f"⏳ Esperando autorización... ({attempt[0]}/{max_attempts})")

            # Try to get token
            import threading

            def check_token():
                token = oauth.poll_for_token(
                    device_info['device_code'],
                    interval=0,  # Don't sleep in poll function
                    max_attempts=1
                )

                if token:
                    # Success!
                    dialog.close()
                    self._test_github_connection(token)

            thread = threading.Thread(target=check_token, daemon=True)
            thread.start()

        # Poll every interval seconds
        timer = QTimer(dialog)
        timer.timeout.connect(poll)
        timer.start(device_info['interval'] * 1000)

    def _test_github_connection(self, token: str):
        """Test GitHub connection and show result."""
        try:
            import requests

            response = requests.get(
                'https://api.github.com/user/repos',
                headers={'Authorization': f'token {token}'},
                params={'per_page': 5},
                timeout=10
            )

            if response.status_code == 200:
                repos = response.json()
                repo_names = '\n'.join([f"• {r['full_name']}" for r in repos[:5]])

                QMessageBox.information(
                    self,
                    "✅ GitHub conectado",
                    f"Conectado exitosamente.\n\n"
                    f"Tus repositorios:\n\n{repo_names}\n\n"
                    "JARVIS puede acceder a tus repos."
                )
            else:
                QMessageBox.warning(
                    self,
                    "Token inválido",
                    f"El token no funciona:\n\n{response.text}"
                )

        except Exception as e:
            QMessageBox.warning(
                self,
                "Error de conexión",
                f"No se pudo probar la conexión:\n\n{str(e)}"
            )

    def _connect_github_OLD(self):
        """Connect GitHub using Personal Access Token."""
        # Check if token already exists
        existing_token = os.getenv('GITHUB_TOKEN')

        if existing_token:
            # Test existing token
            result = QMessageBox.question(
                self,
                "GitHub ya conectado",
                "Ya tienes un token de GitHub configurado.\n\n"
                "¿Quieres probarlo o reemplazarlo?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )

            if result == QMessageBox.StandardButton.Yes:
                # Test connection
                try:
                    from jarvis.tools.builtin.github_oauth_tool import GitHubOAuthTool

                    github = GitHubOAuthTool()
                    test_result = github.execute(operation="list_repos", max_results=5)

                    if test_result.success:
                        repos = test_result.data['repos']
                        repo_names = '\n'.join([f"• {r['name']}" for r in repos[:5]])

                        QMessageBox.information(
                            self,
                            "✅ GitHub conectado",
                            f"Token válido. Tus repositorios:\n\n{repo_names}\n\n"
                            "JARVIS puede acceder a tus repos."
                        )
                        return
                    else:
                        QMessageBox.warning(
                            self,
                            "Token inválido",
                            f"El token actual no funciona:\n\n{test_result.error}\n\n"
                            "Vamos a configurar uno nuevo."
                        )
                except Exception as e:
                    QMessageBox.warning(
                        self,
                        "Error",
                        f"Error al probar el token:\n\n{str(e)}\n\n"
                        "Vamos a configurar uno nuevo."
                    )
            # If No or token invalid, continue to show dialog

        # Show token input dialog
        dialog = QWidget(self, Qt.WindowType.Dialog)
        dialog.setWindowTitle("Conectar GitHub")
        dialog.setFixedSize(500, 280)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        # Instructions
        instructions = QLabel(
            "<b>Personal Access Token (PAT) de GitHub</b><br><br>"
            "1. Ve a: <a href='https://github.com/settings/tokens/new'>github.com/settings/tokens/new</a><br>"
            "2. Nombre: 'JARVIS'<br>"
            "3. Scopes: <code>repo</code>, <code>workflow</code>, <code>gist</code><br>"
            "4. Generate token y cópialo aquí:"
        )
        instructions.setOpenExternalLinks(True)
        instructions.setWordWrap(True)
        layout.addWidget(instructions)

        # Token input
        token_row = QHBoxLayout()
        token_input = QLineEdit()
        token_input.setPlaceholderText("ghp_... o github_pat_...")
        token_input.setEchoMode(QLineEdit.EchoMode.Password)
        show_btn = QPushButton("👁")
        show_btn.setFixedWidth(32)
        show_btn.setCheckable(True)
        show_btn.toggled.connect(
            lambda on: token_input.setEchoMode(
                QLineEdit.EchoMode.Normal if on else QLineEdit.EchoMode.Password
            )
        )
        token_row.addWidget(token_input)
        token_row.addWidget(show_btn)
        layout.addLayout(token_row)

        # Buttons
        button_row = QHBoxLayout()
        save_btn = QPushButton("Guardar y Probar")
        cancel_btn = QPushButton("Cancelar")

        save_btn.clicked.connect(lambda: self._save_github_token(token_input.text().strip(), dialog))
        cancel_btn.clicked.connect(dialog.close)

        button_row.addWidget(cancel_btn)
        button_row.addWidget(save_btn)
        layout.addLayout(button_row)

        dialog.show()

    def _save_github_token(self, token, dialog):
        """Save and test GitHub token."""
        if not token:
            QMessageBox.warning(dialog, "Error", "El token no puede estar vacío.")
            return

        # Validate token format
        if not (token.startswith('ghp_') or token.startswith('github_pat_')):
            QMessageBox.warning(
                dialog,
                "Token inválido",
                "El token debe empezar con 'ghp_' o 'github_pat_'\n\n"
                "Verifica que hayas copiado el token completo."
            )
            return

        # Save to environment file
        env_file = Path.home() / '.jarvis' / '.env'
        env_file.parent.mkdir(parents=True, exist_ok=True)

        # Read existing env vars
        env_vars = {}
        if env_file.exists():
            with open(env_file, 'r') as f:
                for line in f:
                    if '=' in line and not line.startswith('#'):
                        key, val = line.strip().split('=', 1)
                        env_vars[key] = val

        # Update token
        env_vars['GITHUB_TOKEN'] = token

        # Write back
        with open(env_file, 'w') as f:
            f.write("# JARVIS Environment Variables\n")
            f.write("# Auto-generated\n\n")
            for key, val in env_vars.items():
                f.write(f"{key}={val}\n")

        # Update current environment
        os.environ["GITHUB_TOKEN"] = token

        # Also save to old location for compatibility
        if _ENV_FILE.exists():
            set_key(str(_ENV_FILE), "GITHUB_TOKEN", token)

        # Test connection
        try:
            from jarvis.tools.builtin.github_oauth_tool import GitHubOAuthTool

            github = GitHubOAuthTool()
            result = github.execute(operation="list_repos", max_results=5)

            dialog.close()

            if result.success:
                repos = result.data['repos']
                repo_count = result.data['count']
                repo_names = '\n'.join([f"• {r['name']} ({r['language']})" for r in repos[:5]])

                QMessageBox.information(
                    self,
                    "✅ GitHub conectado",
                    f"Token guardado y validado correctamente.\n\n"
                    f"Encontrados {repo_count} repositorios:\n\n{repo_names}\n\n"
                    "JARVIS puede acceder a tus repos."
                )
            else:
                QMessageBox.warning(
                    self,
                    "Token guardado pero con advertencia",
                    f"Token guardado en:\n{env_file}\n\n"
                    f"Pero la prueba de conexión falló:\n{result.error}\n\n"
                    "Verifica los permisos del token."
                )

        except Exception as e:
            dialog.close()
            QMessageBox.warning(
                self,
                "Token guardado",
                f"Token guardado en:\n{env_file}\n\n"
                f"No se pudo probar la conexión:\n{str(e)}\n\n"
                "El token se usará cuando lo necesites."
            )

    def open_api_key_setup_from_chat(self):
        """Called by JARVIS chat when LLM responds with no-key error."""
        self._open_api_key_setup()


def main():
    """Run the desktop application."""
    app = QApplication(sys.argv)
    app.setStyle('Fusion')

    if _MISSING_DEPS:
        window = SetupWindow(_MISSING_DEPS)
        window.show()
        sys.exit(app.exec())

    if _needs_first_run_setup():
        setup_win = ApiKeySetupWindow()

        def _launch_main():
            main_win = RAGDesktopApp()
            main_win.show()

        setup_win.setup_complete.connect(_launch_main)
        setup_win.show()
    else:
        main_win = RAGDesktopApp()
        main_win.show()

    sys.exit(app.exec())


if __name__ == '__main__':
    main()
