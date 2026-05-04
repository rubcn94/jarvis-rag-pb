# JARVIS - AI Assistant with RAG

**A production-ready AI assistant with Retrieval-Augmented Generation (RAG), voice control, and 25+ built-in tools.**

[![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)

---

## ✨ Features

### 🤖 AI Capabilities
- **Multi-LLM Support**: Ollama (local), OpenAI, Anthropic, Groq
- **RAG Pipeline**: FAISS/Qdrant vector store + BM25 hybrid search
- **Embeddings**: BGE-M3 (1024d) or MiniLM (384d) with INT8 quantization
- **Query Expansion**: Domain-specific acronym expansion (Security+, tech)
- **Reranking**: Multilingual BGE reranker for improved relevance
- **Smart Caching**: LLM response cache + embedding cache (10x faster)

### 🎙️ Voice Control
- **Wake Word Detection**: Porcupine or Vosk (offline)
- **Speech-to-Text**: Whisper (local) or Google Cloud STT
- **Text-to-Speech**: Kokoro, Piper, or gTTS
- **24/7 Daemon**: Qt-based background service with status widget

### 🛠️ 25+ Built-in Tools
- **File Operations**: Read, write, search, directory navigation
- **Web**: Browser control, search, URL fetching
- **Gmail**: Read, search, send, delete emails (OAuth 2.0)
- **Google Drive**: Upload, download, search, bulk operations
- **YouTube**: Subtitle extraction (multi-language)
- **System**: Process management, clipboard, smart launcher
- **Security**: Sandboxed execution, permission levels, audit logging

### 🔒 Security
- **4-Level Permission System**: NONE → READ → WRITE → ADMIN
- **Path Validation**: Blocked extensions (.exe, .dll), size limits, traversal prevention
- **Tool Timeout**: 30s default (configurable)
- **Audit Logging**: Persistent SQLite logs with immutable records
- **OAuth 2.0**: Secure Gmail/Drive integration

### ⚡ Performance Optimizations
- **Parallelization**: 8-12x faster ingestion with ThreadPoolExecutor
- **Batched Embeddings**: 10x faster vs individual
- **GPU Support**: CUDA/MPS auto-detection
- **Rolling Window**: Max 50k chunks (prevents OOM)
- **Lazy BM25 Rebuild**: -50% ingestion time

---

## 📦 Installation

### Prerequisites
- **Python 3.10+** (tested on 3.10, 3.11, 3.12, 3.14)
- **Ollama** (optional, for local LLMs): [ollama.com](https://ollama.com/)
- **Git**

### Quick Start

```bash
# Clone repository
git clone https://github.com/YOUR_USERNAME/JARVIS-RAG.git
cd JARVIS-RAG

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies (auto-installs on first run)
pip install -r config/requirements.txt

# Copy environment template
cp .env.example .env

# Edit .env with your settings
nano .env

# Run desktop app
python bin/app_desktop_full.py
```

### Configuration

Edit `.env`:

```bash
# LLM Provider
JARVIS_LLM_PROVIDER=ollama  # or: openai, anthropic, groq
LLM_MODEL=llama3.2:3b       # or: gpt-4o-mini, claude-sonnet-4

# API Keys (if using cloud LLMs)
# OPENAI_API_KEY=sk-...
# ANTHROPIC_API_KEY=sk-ant-...
# GROQ_API_KEY=gsk_...

# Google OAuth (for Gmail/Drive tools)
# GOOGLE_CLIENT_ID=YOUR_CLIENT_ID.apps.googleusercontent.com
# GOOGLE_CLIENT_SECRET=GOCSPX-YOUR_SECRET

# RAG Configuration
RAG_EMBEDDING_BACKEND=auto  # auto, bge-m3, minilm
RAG_CHUNK_SIZE=700
RAG_CHUNK_OVERLAP=70
RAG_CONTEXT_BUDGET=1500

# Security
JARVIS_PERMISSION_LEVEL=NORMAL  # NONE, READ, WRITE, ADMIN
```

---

## 🚀 Usage

### Desktop Application (Gradio UI)

```bash
python bin/app_desktop_full.py
```

Features:
- **RAG Search**: Ingest documents + semantic search
- **JARVIS Chat**: Natural language commands with tool execution
- **Gmail Cleaner**: Multi-account email management
- **Voice Daemon**: Control via voice commands

### Voice Daemon (Background Service)

```bash
python bin/jarvis_voice_daemon_qt.py
```

Say **"Jarvis"** (wake word) then:
- "Open calculator"
- "Search for Python documentation"
- "Read my latest emails"

### Command-Line Interface

```bash
# Interactive REPL
python bin/cli.py

# Single query
python bin/cli.py --query "What is RAG?"

# RAG search with context
python bin/cli.py rag --query "explain vector databases" --top-k 5
```

---

## 📁 Project Structure

```
JARVIS-RAG/
├── bin/                      # Executables (UI, CLI, daemon)
├── jarvis/                   # Core assistant
│   ├── orchestrator.py       # Main orchestration logic
│   ├── tools/                # Tool system (25+ tools)
│   ├── voice/                # Voice control
│   └── security/             # Security manager
├── retrieval/                # RAG components
│   ├── embeddings.py         # BGE-M3, MiniLM
│   ├── vector_store.py       # FAISS + BM25 hybrid
│   └── reranker.py           # Multilingual reranker
├── ingestion/                # Document processing
├── llm/                      # LLM providers
├── docs/                     # Documentation
├── tests/                    # Tests
└── .env.example              # Environment template
```

---

## 📖 Documentation

Comprehensive docs in `docs/`:

- **[Quick Start](docs/INICIO_RAPIDO.md)** - Daily usage guide
- **[Architecture](docs/ARQUITECTURA_RAG_COMPLETA.md)** - System design
- **[OAuth Setup](docs/OAUTH_SETUP.md)** - Gmail/Drive integration
- **[Voice Guide](docs/VOICE_DAEMON_GUIDE.md)** - Voice control setup
- **[Tool System](docs/guides/TOOL_SYSTEM_GUIDE.md)** - Creating custom tools

---

## 🤝 Contributing

Contributions welcome! Please:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

**Code style:** Follow PEP 8, use type hints, add docstrings, run `black`.

---

## 🛡️ Security

**Report vulnerabilities:** Open a GitHub issue or contact privately.

**Security features:**
- No hardcoded credentials (`.env` only)
- OAuth 2.0 for Google services
- Sandboxed tool execution
- Path traversal prevention
- Audit logging

---

## 📜 License

This project is licensed under the **MIT License** - see [LICENSE](LICENSE) file.

---

## 🙏 Acknowledgments

- **LangChain** - LLM orchestration patterns
- **FAISS** - Vector similarity search
- **Sentence Transformers** - Embedding models
- **Ollama** - Local LLM inference
- **Gradio** & **PyQt6** - UI frameworks

---

## 📊 Performance Benchmarks

| Operation | Speed | Notes |
|---|---|---|
| Document Ingestion | 8-12x faster | Parallelized |
| Batched Embeddings | 10x faster | vs individual calls |
| GPU Acceleration | 5-10x faster | CUDA/MPS vs CPU |
| Query Expansion Cache | 60-80% hit rate | LRU (256 entries) |
| Hybrid Search | +20% recall | vs vector-only |
| Reranking | +30% relevance | Multilingual BGE-m3 |

---

**Built with ❤️ for AI enthusiasts and developers**

**Star ⭐ this repo if you find it useful!**
"# jarvis-rag-pb" 
