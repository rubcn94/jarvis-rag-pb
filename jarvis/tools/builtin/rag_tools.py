"""RAG Management Tools for JARVIS.

Provides natural language interface to RAG Pipeline operations:
- Ingest documents
- Search RAG index
- List indexed documents
- Delete documents
- Get RAG statistics
"""
import logging
from pathlib import Path

from jarvis.security import Permission
from jarvis.tools import BaseTool, ToolParameter, ToolResult
from jarvis.tools.tool_registry import ParameterType

logger = logging.getLogger(__name__)


class IngestDocumentTool(BaseTool):
    """Ingest document(s) into RAG index.

    Natural language examples:
      - "Ingiere el archivo README.md"
      - "Añade este PDF al RAG"
      - "Indexa todos los archivos .md de la carpeta docs"
    """

    def __init__(self, rag_pipeline=None):
        """Initialize with RAG pipeline.

        Args:
            rag_pipeline: RAG Pipeline instance (lazy loaded if None)
        """
        self._rag_pipeline = rag_pipeline

    @property
    def rag_pipeline(self):
        """Lazy-load RAG pipeline."""
        if self._rag_pipeline is None:
            from rag_pipeline import RAGPipeline
            self._rag_pipeline = RAGPipeline()
        return self._rag_pipeline

    @property
    def name(self) -> str:
        return "ingest_document"

    @property
    def description(self) -> str:
        return "Ingest document(s) into RAG index for semantic search"

    @property
    def category(self) -> str:
        return "rag"

    @property
    def required_permission(self) -> Permission:
        return Permission.WRITE  # Modifying RAG index

    def parameters(self) -> list[ToolParameter]:
        return [
            ToolParameter(
                name="paths",
                type=ParameterType.LIST,
                description="List of file/folder paths to ingest",
                required=True
            )
        ]

    def execute(self, **kwargs) -> ToolResult:
        """Execute document ingestion."""
        paths = kwargs.get('paths', [])

        if not paths:
            return self.format_error("No paths provided")

        try:
            # Expand folders to files
            file_paths = []
            for path_str in paths:
                path = Path(path_str)
                if path.is_dir():
                    # Get all supported files in folder
                    for ext in ['.txt', '.md', '.pdf', '.html', '.json']:
                        file_paths.extend([str(f) for f in path.rglob(f'*{ext}')])
                elif path.is_file():
                    file_paths.append(str(path))
                else:
                    logger.warning(f"Path not found: {path_str}")

            if not file_paths:
                return self.format_error("No valid files found")

            # Ingest (RAGPipeline has its own security validation)
            result = self.rag_pipeline.ingest(file_paths, save=True)

            return self.format_success(
                data={
                    'message': f"Ingested {len(file_paths)} file(s), created {len(result.get('chunks', []))} chunks",
                    'files_ingested': len(file_paths),
                    'chunks_created': len(result.get('chunks', [])),
                    'files': file_paths
                }
            )

        except Exception as e:
            logger.error(f"Error ingesting documents: {e}")
            return self.format_error(str(e))


class SearchRAGTool(BaseTool):
    """Search in RAG index using semantic similarity.

    Natural language examples:
      - "Busca 'security' en los documentos RAG"
      - "¿Qué dicen los documentos sobre authentication?"
    """

    def __init__(self, rag_pipeline=None):
        self._rag_pipeline = rag_pipeline

    @property
    def rag_pipeline(self):
        if self._rag_pipeline is None:
            from rag_pipeline import RAGPipeline
            self._rag_pipeline = RAGPipeline()
        return self._rag_pipeline

    @property
    def name(self) -> str:
        return "search_rag"

    @property
    def description(self) -> str:
        return "Search for content in RAG index using semantic similarity"

    @property
    def category(self) -> str:
        return "rag"

    @property
    def required_permission(self) -> Permission:
        return Permission.READ

    def parameters(self) -> list[ToolParameter]:
        return [
            ToolParameter(
                name="query",
                type=ParameterType.STRING,
                description="Search query",
                required=True
            ),
            ToolParameter(
                name="top_k",
                type=ParameterType.INTEGER,
                description="Number of results to return",
                required=False,
                default=5
            )
        ]

    def execute(self, **kwargs) -> ToolResult:
        """Execute RAG search."""
        query = kwargs.get('query', '')
        top_k = kwargs.get('top_k', 5)

        if not query:
            return self.format_error("Query is required")

        try:
            # Check if index has documents
            stats = self.rag_pipeline.get_index_stats()
            if stats['total_documents'] == 0:
                return self.format_error("RAG index is empty. Ingest documents first.")

            # Query RAG
            result = self.rag_pipeline.query(query, top_k=top_k, use_llm=False)

            # Format results
            chunks = result.get('chunks', [])
            formatted_results = []
            for i, chunk in enumerate(chunks, 1):
                formatted_results.append({
                    'rank': i,
                    'file': chunk.get('file_path', 'unknown'),
                    'score': chunk.get('score', 0),
                    'text_preview': chunk.get('text', '')[:200] + '...'
                })

            return self.format_success(
                data={
                    'message': f"Found {len(formatted_results)} results for '{query}'",
                    'query': query,
                    'results_count': len(formatted_results),
                    'results': formatted_results
                }
            )

        except Exception as e:
            logger.error(f"Error searching RAG: {e}")
            return self.format_error(str(e))


class ListRAGDocsTool(BaseTool):
    """List all documents indexed in RAG.

    Natural language examples:
      - "Muestra los documentos indexados"
      - "¿Qué archivos están en el RAG?"
      - "Lista documentos en el índice"
    """

    def __init__(self, rag_pipeline=None):
        self._rag_pipeline = rag_pipeline

    @property
    def rag_pipeline(self):
        if self._rag_pipeline is None:
            from rag_pipeline import RAGPipeline
            self._rag_pipeline = RAGPipeline()
        return self._rag_pipeline

    @property
    def name(self) -> str:
        return "list_rag_docs"

    @property
    def description(self) -> str:
        return "List all documents in RAG index with metadata"

    @property
    def category(self) -> str:
        return "rag"

    @property
    def required_permission(self) -> Permission:
        return Permission.READ

    def parameters(self) -> list[ToolParameter]:
        return []  # No parameters needed

    def execute(self, **kwargs) -> ToolResult:
        """List RAG documents."""
        try:
            docs = self.rag_pipeline.list_indexed_documents()

            if not docs:
                return self.format_success(
                    data={
                        'message': "RAG index is empty",
                        'documents': []
                    }
                )

            return self.format_success(
                data={
                    'message': f"Found {len(docs)} document(s) in RAG index",
                    'total_documents': len(docs),
                    'documents': docs
                }
            )

        except Exception as e:
            logger.error(f"Error listing RAG documents: {e}")
            return self.format_error(str(e))


class DeleteRAGDocTool(BaseTool):
    """Remove document from RAG index.

    Natural language examples:
      - "Elimina el documento README.md del índice"
      - "Borra test.pdf del RAG"
      - "Elimina todos los documentos de la carpeta old/"
    """

    def __init__(self, rag_pipeline=None):
        self._rag_pipeline = rag_pipeline

    @property
    def rag_pipeline(self):
        if self._rag_pipeline is None:
            from rag_pipeline import RAGPipeline
            self._rag_pipeline = RAGPipeline()
        return self._rag_pipeline

    @property
    def name(self) -> str:
        return "delete_rag_doc"

    @property
    def description(self) -> str:
        return "Remove document(s) from RAG index"

    @property
    def category(self) -> str:
        return "rag"

    @property
    def required_permission(self) -> Permission:
        return Permission.WRITE  # Modifying RAG index

    @property
    def dangerous(self) -> bool:
        return True  # Deleting data

    def parameters(self) -> list[ToolParameter]:
        return [
            ToolParameter(
                name="file_path",
                type=ParameterType.PATH,
                description="Path of document to remove",
                required=True
            )
        ]

    def execute(self, **kwargs) -> ToolResult:
        """Delete document from RAG."""
        file_path = kwargs.get('file_path', '')

        if not file_path:
            return self.format_error("File path is required")

        try:
            result = self.rag_pipeline.delete_document(file_path)

            if result['success']:
                result['message'] = f"Deleted document: {file_path} ({result['chunks_removed']} chunks)"
                return self.format_success(data=result)
            else:
                return self.format_error(result.get('error', 'Failed to delete document'))

        except Exception as e:
            logger.error(f"Error deleting RAG document: {e}")
            return self.format_error(str(e))


class RAGStatsTool(BaseTool):
    """Get RAG index statistics.

    Natural language examples:
      - "¿Cuántos documentos hay en el RAG?"
      - "Muestra estadísticas del índice"
      - "¿Cuál es el estado del RAG?"
    """

    def __init__(self, rag_pipeline=None):
        self._rag_pipeline = rag_pipeline

    @property
    def rag_pipeline(self):
        if self._rag_pipeline is None:
            from rag_pipeline import RAGPipeline
            self._rag_pipeline = RAGPipeline()
        return self._rag_pipeline

    @property
    def name(self) -> str:
        return "rag_stats"

    @property
    def description(self) -> str:
        return "Get RAG index statistics (documents, chunks, tokens, storage)"

    @property
    def category(self) -> str:
        return "rag"

    @property
    def required_permission(self) -> Permission:
        return Permission.READ

    def parameters(self) -> list[ToolParameter]:
        return []  # No parameters needed

    def execute(self, **kwargs) -> ToolResult:
        """Get RAG statistics."""
        try:
            stats = self.rag_pipeline.get_index_stats()

            stats['message'] = f"RAG Index: {stats['total_documents']} documents, {stats['total_chunks']} chunks, {stats['total_tokens']} tokens"
            return self.format_success(data=stats)

        except Exception as e:
            logger.error(f"Error getting RAG stats: {e}")
            return self.format_error(str(e))
