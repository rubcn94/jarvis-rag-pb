"""Google Drive tool with OAuth 2.0 for document ingestion."""

import logging
import os
import pickle
from datetime import datetime
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from ...security.security_manager import Permission
from ..base_tool import BaseTool
from ..tool_registry import ParameterType, ToolParameter, ToolResult

logger = logging.getLogger(__name__)

# OAuth 2.0 scopes for Google Drive
SCOPES = [
    'https://www.googleapis.com/auth/drive.readonly',  # Read files
    'https://www.googleapis.com/auth/drive.metadata.readonly'  # Read metadata
]

# Token storage
TOKEN_DIR = Path.home() / '.jarvis' / 'tokens'
TOKEN_FILE = TOKEN_DIR / 'gdrive_token.pickle'
CREDENTIALS_FILE = Path(__file__).parent.parent.parent.parent / 'config' / 'gdrive_credentials.json'


class GDriveOAuthTool(BaseTool):
    """Tool for Google Drive access using OAuth 2.0 (document ingestion for RAG)."""

    def __init__(self):
        super().__init__()
        self._service = None
        TOKEN_DIR.mkdir(parents=True, exist_ok=True)

    @property
    def name(self) -> str:
        return "gdrive_oauth"

    @property
    def description(self) -> str:
        return "Access Google Drive files for RAG ingestion using OAuth 2.0"

    @property
    def category(self) -> str:
        return "data_ingestion"

    @property
    def required_permission(self) -> Permission:
        return Permission.READ

    def parameters(self) -> list[ToolParameter]:
        """Define tool parameters."""
        return [
            ToolParameter(
                name="operation",
                type=ParameterType.STRING,
                description="Operation: 'list', 'download', 'search', or 'get_metadata'",
                required=True
            ),
            ToolParameter(
                name="file_id",
                type=ParameterType.STRING,
                description="Google Drive file ID",
                required=False
            ),
            ToolParameter(
                name="query",
                type=ParameterType.STRING,
                description="Search query (e.g., 'name contains \"report\"')",
                required=False
            ),
            ToolParameter(
                name="folder_id",
                type=ParameterType.STRING,
                description="Folder ID to list files from (default: root)",
                required=False
            ),
            ToolParameter(
                name="max_results",
                type=ParameterType.INTEGER,
                description="Maximum number of files to return",
                required=False,
                default=100
            ),
            ToolParameter(
                name="download_path",
                type=ParameterType.STRING,
                description="Local path to save downloaded file",
                required=False
            ),
            ToolParameter(
                name="mime_type",
                type=ParameterType.STRING,
                description="Filter by MIME type (e.g., 'application/pdf')",
                required=False
            )
        ]

    def _get_credentials(self) -> Credentials | None:
        """Get OAuth 2.0 credentials with automatic browser flow."""
        creds = None

        # Load existing token
        if TOKEN_FILE.exists():
            try:
                with open(TOKEN_FILE, 'rb') as token:
                    creds = pickle.load(token)
            except Exception as e:
                logger.warning(f"Failed to load saved token: {e}")

        # Refresh or create new token
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                try:
                    creds.refresh(Request())
                    logger.info("Google Drive OAuth token refreshed")
                except Exception as e:
                    logger.warning(f"Token refresh failed: {e}")
                    creds = None

            if not creds:
                if not CREDENTIALS_FILE.exists():
                    logger.error(f"Google Drive credentials not found: {CREDENTIALS_FILE}")
                    logger.info("See: https://developers.google.com/drive/api/quickstart/python")
                    return None

                try:
                    flow = InstalledAppFlow.from_client_secrets_file(
                        str(CREDENTIALS_FILE), SCOPES
                    )
                    creds = flow.run_local_server(port=0)
                    logger.info("Google Drive OAuth authorization completed")
                except Exception as e:
                    logger.error(f"OAuth authorization failed: {e}")
                    return None

            # Save token
            try:
                with open(TOKEN_FILE, 'wb') as token:
                    pickle.dump(creds, token)
            except Exception as e:
                logger.warning(f"Failed to save token: {e}")

        return creds

    def _get_service(self):
        """Get Google Drive API service."""
        if self._service is None:
            creds = self._get_credentials()
            if not creds:
                raise RuntimeError("Failed to obtain Google Drive OAuth credentials")
            self._service = build('drive', 'v3', credentials=creds)
        return self._service

    def execute(
        self,
        operation: str,
        file_id: str | None = None,
        query: str | None = None,
        folder_id: str | None = None,
        max_results: int = 100,
        download_path: str | None = None,
        mime_type: str | None = None
    ) -> ToolResult:
        """Execute Google Drive operation."""
        try:
            service = self._get_service()

            if operation == "list":
                return self._list_files(service, folder_id, max_results, mime_type)
            elif operation == "download":
                return self._download_file(service, file_id, download_path)
            elif operation == "search":
                return self._search_files(service, query, max_results, mime_type)
            elif operation == "get_metadata":
                return self._get_metadata(service, file_id)
            else:
                return ToolResult(
                    success=False,
                    error=f"Unknown operation: {operation}"
                )

        except RuntimeError as e:
            return ToolResult(
                success=False,
                error=str(e),
                metadata={"hint": "Run again to re-authorize with Google"}
            )
        except Exception as e:
            logger.error(f"Google Drive operation failed: {e}", exc_info=True)
            return ToolResult(
                success=False,
                error=f"Operation failed: {str(e)}"
            )

    def _list_files(
        self,
        service,
        folder_id: str | None,
        max_results: int,
        mime_type: str | None
    ) -> ToolResult:
        """List files from Drive."""
        try:
            # Build query
            query_parts = []
            if folder_id:
                query_parts.append(f"'{folder_id}' in parents")
            if mime_type:
                query_parts.append(f"mimeType='{mime_type}'")

            query_str = " and ".join(query_parts) if query_parts else None

            # List files
            results = service.files().list(
                q=query_str,
                pageSize=max_results,
                fields="files(id, name, mimeType, size, modifiedTime, webViewLink)"
            ).execute()

            files = results.get('files', [])

            return ToolResult(
                success=True,
                data={
                    "message": f"Found {len(files)} file(s)",
                    "count": len(files),
                    "files": [
                        {
                            "id": f['id'],
                            "name": f['name'],
                            "mime_type": f.get('mimeType', ''),
                            "size": int(f.get('size', 0)) if 'size' in f else None,
                            "modified": f.get('modifiedTime', ''),
                            "link": f.get('webViewLink', '')
                        }
                        for f in files
                    ]
                }
            )

        except Exception as e:
            logger.error(f"Failed to list files: {e}")
            return ToolResult(success=False, error=str(e))

    def _download_file(
        self,
        service,
        file_id: str | None,
        download_path: str | None
    ) -> ToolResult:
        """Download file from Drive."""
        if not file_id:
            return ToolResult(
                success=False,
                error="Missing required parameter: file_id"
            )

        try:
            import io
            from googleapiclient.http import MediaIoBaseDownload

            # Get file metadata
            file_metadata = service.files().get(
                fileId=file_id,
                fields="name, mimeType, size"
            ).execute()

            # Determine download path
            if not download_path:
                download_path = file_metadata['name']

            # Download file
            request = service.files().get_media(fileId=file_id)
            file_handle = io.BytesIO()

            downloader = MediaIoBaseDownload(file_handle, request)
            done = False
            while not done:
                status, done = downloader.next_chunk()

            # Save to disk
            with open(download_path, 'wb') as f:
                f.write(file_handle.getvalue())

            return ToolResult(
                success=True,
                data={
                    "message": f"File downloaded to {download_path}",
                    "file_id": file_id,
                    "name": file_metadata['name'],
                    "path": str(Path(download_path).absolute()),
                    "size": int(file_metadata.get('size', 0)) if 'size' in file_metadata else None,
                    "mime_type": file_metadata.get('mimeType', '')
                }
            )

        except Exception as e:
            logger.error(f"Failed to download file: {e}")
            return ToolResult(success=False, error=str(e))

    def _search_files(
        self,
        service,
        query: str | None,
        max_results: int,
        mime_type: str | None
    ) -> ToolResult:
        """Search files in Drive."""
        if not query:
            return ToolResult(
                success=False,
                error="Missing required parameter: query"
            )

        try:
            # Build full query
            query_parts = [query]
            if mime_type:
                query_parts.append(f"mimeType='{mime_type}'")

            full_query = " and ".join(query_parts)

            results = service.files().list(
                q=full_query,
                pageSize=max_results,
                fields="files(id, name, mimeType, size, modifiedTime, webViewLink)"
            ).execute()

            files = results.get('files', [])

            return ToolResult(
                success=True,
                data={
                    "message": f"Found {len(files)} file(s) matching '{query}'",
                    "count": len(files),
                    "query": query,
                    "files": [
                        {
                            "id": f['id'],
                            "name": f['name'],
                            "mime_type": f.get('mimeType', ''),
                            "size": int(f.get('size', 0)) if 'size' in f else None,
                            "modified": f.get('modifiedTime', ''),
                            "link": f.get('webViewLink', '')
                        }
                        for f in files
                    ]
                }
            )

        except Exception as e:
            logger.error(f"Search failed: {e}")
            return ToolResult(success=False, error=str(e))

    def _get_metadata(self, service, file_id: str | None) -> ToolResult:
        """Get file metadata."""
        if not file_id:
            return ToolResult(
                success=False,
                error="Missing required parameter: file_id"
            )

        try:
            file_metadata = service.files().get(
                fileId=file_id,
                fields="id, name, mimeType, size, modifiedTime, createdTime, webViewLink, owners"
            ).execute()

            return ToolResult(
                success=True,
                data={
                    "message": "Metadata retrieved successfully",
                    "file": {
                        "id": file_metadata['id'],
                        "name": file_metadata['name'],
                        "mime_type": file_metadata.get('mimeType', ''),
                        "size": int(file_metadata.get('size', 0)) if 'size' in file_metadata else None,
                        "created": file_metadata.get('createdTime', ''),
                        "modified": file_metadata.get('modifiedTime', ''),
                        "link": file_metadata.get('webViewLink', ''),
                        "owners": [
                            owner.get('emailAddress', owner.get('displayName', 'Unknown'))
                            for owner in file_metadata.get('owners', [])
                        ]
                    }
                }
            )

        except Exception as e:
            logger.error(f"Failed to get metadata: {e}")
            return ToolResult(success=False, error=str(e))
