"""Google Drive bulk download tool with compression support."""

import logging
import os
import shutil
import tempfile
from pathlib import Path
from typing import Optional

from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload

from ...security.security_manager import Permission
from ..base_tool import BaseTool
from ..tool_registry import ParameterType, ToolParameter, ToolResult

logger = logging.getLogger(__name__)

# OAuth scopes - Google Photos API
SCOPES = [
    'https://www.googleapis.com/auth/photoslibrary.readonly'  # Google Photos API (read-only access)
]

# Token storage (multi-account support like Gmail Cleaner)
BASE_DIR = Path(__file__).parent.parent.parent.parent
GDRIVE_CREDENTIALS_DIR = BASE_DIR / 'gdrive_credentials'
GDRIVE_TOKENS_DIR = BASE_DIR / 'gdrive_tokens'

# Ensure directories exist
GDRIVE_CREDENTIALS_DIR.mkdir(exist_ok=True)
GDRIVE_TOKENS_DIR.mkdir(exist_ok=True)

# Image MIME types
IMAGE_MIME_TYPES = [
    'image/jpeg',
    'image/jpg',
    'image/png',
    'image/gif',
    'image/webp',
    'image/bmp',
    'image/svg+xml',
    'image/heic',
    'image/heif'
]


class DriveBulkDownloadTool(BaseTool):
    """Tool for bulk downloading photos from Google Photos with compression.

    Downloads photos synced from your phone to Google Photos (photos.google.com).
    Supports multiple Google accounts - always prompts for account selection.
    """

    def __init__(self):
        super().__init__()
        self._service = None

    @property
    def name(self) -> str:
        return "drive_bulk_download"

    @property
    def description(self) -> str:
        return "Descarga masiva de fotos de Google Photos (fotos sincronizadas del móvil) y comprime en ZIP/RAR"

    @property
    def category(self) -> str:
        return "data_management"

    @property
    def required_permission(self) -> Permission:
        return Permission.READ

    def parameters(self) -> list[ToolParameter]:
        """Define tool parameters."""
        return [
            ToolParameter(
                name="email",
                type=ParameterType.STRING,
                description="Email de la cuenta de Google Drive (opcional, se pedirá si no se especifica)",
                required=False,
                default=None
            ),
            ToolParameter(
                name="file_type",
                type=ParameterType.STRING,
                description="Tipo de archivos: 'images', 'documents', 'all'",
                required=False,
                default="images"
            ),
            ToolParameter(
                name="output_path",
                type=ParameterType.STRING,
                description="Ruta de salida para el archivo comprimido",
                required=False,
                default=None
            ),
            ToolParameter(
                name="compression_format",
                type=ParameterType.STRING,
                description="Formato: 'zip' o 'rar' (requiere WinRAR instalado)",
                required=False,
                default="zip"
            ),
            ToolParameter(
                name="max_files",
                type=ParameterType.INTEGER,
                description="Máximo número de archivos a descargar",
                required=False,
                default=1000
            ),
            ToolParameter(
                name="folder_id",
                type=ParameterType.STRING,
                description="ID de carpeta específica (opcional)",
                required=False,
                default=None
            )
        ]

    def _get_configured_accounts(self) -> list[str]:
        """Get list of configured Google Drive accounts."""
        accounts = []
        for creds_file in GDRIVE_CREDENTIALS_DIR.glob("*.json"):
            if creds_file.stem != "credentials.example":
                accounts.append(creds_file.stem)
        return accounts

    def _get_credentials(self, email: str) -> Optional[Credentials]:
        """Get or refresh Google Photos credentials for specific account.

        ALWAYS prompts for account selection and re-authorization to ensure correct scopes.

        Args:
            email: Email address of the Google account

        Returns:
            Credentials object or None if failed
        """
        import pickle

        token_file = GDRIVE_TOKENS_DIR / f"{email}.pickle"

        # DELETE old token to force re-authentication with correct scopes
        if token_file.exists():
            logger.info("Borrando token antiguo para forzar nueva autenticación...")
            token_file.unlink()

        # Try account-specific credentials first, fallback to default config/gdrive_credentials.json
        creds_file = GDRIVE_CREDENTIALS_DIR / f"{email}.json"
        if not creds_file.exists():
            # Fallback to default credentials file
            default_creds = BASE_DIR / 'config' / 'gdrive_credentials.json'
            if default_creds.exists():
                creds_file = default_creds
                logger.info(f"Using default credentials file")
            else:
                raise FileNotFoundError(
                    f"No credentials found!\n"
                    f"Tried:\n"
                    f"  1. gdrive_credentials/{email}.json\n"
                    f"  2. config/gdrive_credentials.json\n"
                    f"Please download OAuth credentials from Google Cloud Console"
                )

        # ALWAYS force new authentication with consent screen
        logger.info("Abriendo navegador para seleccionar cuenta y autorizar permisos...")
        logger.info(f"Permisos solicitados: {SCOPES}")

        flow = InstalledAppFlow.from_client_secrets_file(
            str(creds_file), SCOPES
        )

        # Force account selection AND consent screen every time
        creds = flow.run_local_server(
            port=0,
            prompt='consent'  # Force consent screen (not just select_account)
        )

        # Save token
        with open(token_file, 'wb') as token:
            pickle.dump(creds, token)

        logger.info("✅ Autenticación completada correctamente")
        logger.info(f"Token scopes: {creds.scopes}")
        logger.info(f"Token válido: {creds.valid}")
        return creds

    def _get_service(self, email: str):
        """Get Google Photos service for specific account.

        Args:
            email: Email address of the Google account

        Returns:
            Google Photos API service
        """
        creds = self._get_credentials(email)
        if not creds:
            raise Exception(f"No se pudo autenticar con Google Photos para {email}")
        return build('photoslibrary', 'v1', credentials=creds, static_discovery=False)

    def _get_mime_types(self, file_type: str) -> list[str]:
        """Get MIME types based on file type filter."""
        if file_type == "images":
            return IMAGE_MIME_TYPES
        elif file_type == "documents":
            return [
                'application/pdf',
                'application/msword',
                'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
                'text/plain'
            ]
        else:  # all
            return []

    def _list_files(self, email: str, file_type: str, max_files: int, folder_id: Optional[str] = None) -> list:
        """List media items from Google Photos.

        Args:
            email: Google account email
            file_type: Filter type ('images', 'videos', 'all')
            max_files: Maximum items to fetch
            folder_id: Album ID (optional, None = all photos)

        Returns:
            List of media items with id, filename, mimeType, baseUrl
        """
        service = self._get_service(email)

        logger.info(f"Listing photos from Google Photos for {email}...")
        logger.info(f"File type filter: {file_type}")
        logger.info(f"Max files: {max_files}")
        logger.info(f"Folder ID: {folder_id}")

        media_items = []
        page_token = None

        # Build request body
        body = {
            'pageSize': min(100, max_files)  # Google Photos API max is 100 per page
        }

        # Filter by album if specified
        if folder_id:
            body['albumId'] = folder_id

        # Filter by media type
        if file_type == "images":
            body['filters'] = {
                'mediaTypeFilter': {
                    'mediaTypes': ['PHOTO']
                }
            }
        elif file_type == "videos":
            body['filters'] = {
                'mediaTypeFilter': {
                    'mediaTypes': ['VIDEO']
                }
            }
        # 'all' = no filter

        # Paginate through results
        while len(media_items) < max_files:
            if page_token:
                body['pageToken'] = page_token

            try:
                results = service.mediaItems().search(body=body).execute()
            except Exception as e:
                logger.error(f"Error listing photos: {e}")
                logger.error(f"Request body was: {body}")
                import traceback
                logger.error(f"Full traceback: {traceback.format_exc()}")
                break

            items = results.get('mediaItems', [])
            if not items:
                break

            # Convert to standard format
            for item in items:
                media_items.append({
                    'id': item['id'],
                    'name': item.get('filename', f"photo_{item['id']}.jpg"),
                    'mimeType': item.get('mimeType', 'image/jpeg'),
                    'baseUrl': item.get('baseUrl'),  # Download URL
                    'productUrl': item.get('productUrl')  # Google Photos URL
                })

                if len(media_items) >= max_files:
                    break

            page_token = results.get('nextPageToken')
            if not page_token:
                break

        logger.info(f"Found {len(media_items)} photos/videos in Google Photos")
        return media_items

    def _download_file(self, email: str, file_id: str, file_name: str, dest_dir: Path, base_url: str = None) -> bool:
        """Download a single photo from Google Photos.

        Args:
            email: Google account (not used for download, but kept for consistency)
            file_id: Media item ID
            file_name: Filename to save as
            dest_dir: Destination directory
            base_url: Base URL from Google Photos API

        Returns:
            True if successful, False otherwise
        """
        try:
            if not base_url:
                logger.error(f"No base URL provided for {file_name}")
                return False

            # Google Photos download URL format: baseUrl=d (download original)
            download_url = f"{base_url}=d"

            file_path = dest_dir / file_name

            # Download using requests
            import requests
            response = requests.get(download_url, stream=True, timeout=30)
            response.raise_for_status()

            # Write to file
            with open(file_path, 'wb') as fh:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        fh.write(chunk)

            logger.info(f"Downloaded: {file_name}")
            return True

        except Exception as e:
            logger.error(f"Error downloading {file_name}: {e}")
            return False

    def _compress_directory(self, source_dir: Path, output_path: Path, compression_format: str) -> bool:
        """Compress directory to ZIP or RAR."""
        try:
            if compression_format == "zip":
                # Use Python's zipfile
                import zipfile
                with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                    for file in source_dir.rglob('*'):
                        if file.is_file():
                            zipf.write(file, file.relative_to(source_dir))
                logger.info(f"Created ZIP: {output_path}")
                return True

            elif compression_format == "rar":
                # Use WinRAR command line
                rar_exe = r"C:\Program Files\WinRAR\WinRAR.exe"
                if not Path(rar_exe).exists():
                    logger.error("WinRAR not found. Install from: https://www.win-rar.com/")
                    return False

                import subprocess
                cmd = [rar_exe, "a", "-r", str(output_path), str(source_dir / "*")]
                result = subprocess.run(cmd, capture_output=True)

                if result.returncode == 0:
                    logger.info(f"Created RAR: {output_path}")
                    return True
                else:
                    logger.error(f"RAR creation failed: {result.stderr.decode()}")
                    return False

            else:
                logger.error(f"Unsupported compression format: {compression_format}")
                return False

        except Exception as e:
            logger.error(f"Compression error: {e}")
            return False

    def execute(
        self,
        email: Optional[str] = None,
        file_type: str = "images",
        output_path: Optional[str] = None,
        compression_format: str = "zip",
        max_files: int = 1000,
        folder_id: Optional[str] = None
    ) -> ToolResult:
        """Execute bulk download and compression.

        Args:
            email: Google account email (optional, will prompt in browser)
            file_type: Type of files to download
            output_path: Output file path
            compression_format: zip or rar
            max_files: Maximum files to download
            folder_id: Specific folder ID

        Returns:
            ToolResult with download stats
        """
        try:
            # If no email specified, use a default identifier
            # OAuth will prompt user to choose account in browser
            if not email:
                email = "default"

            # Default output path
            if not output_path:
                # Try to find Downloads folder (works on any PC)
                downloads_dir = None
                username = os.getenv('USERNAME') or os.getenv('USER') or 'user'

                possible_paths = [
                    Path.home() / "Downloads",  # Standard location (works on most systems)
                    Path(f"D:/Users/{username}/Downloads"),  # Alternative D: drive
                    Path(f"C:/Users/{username}/Downloads"),  # Alternative C: drive
                    Path.cwd()  # Fallback to current directory
                ]

                for path in possible_paths:
                    if path.exists():
                        downloads_dir = path
                        logger.info(f"Using Downloads folder: {downloads_dir}")
                        break

                if not downloads_dir:
                    downloads_dir = Path.cwd()
                    logger.warning(f"Downloads folder not found, using current directory: {downloads_dir}")

                timestamp = __import__('datetime').datetime.now().strftime("%Y%m%d_%H%M%S")
                output_filename = f"GoogleDrive_{file_type}_{timestamp}.{compression_format}"
                output_path = str(downloads_dir / output_filename)

            output_path = Path(output_path)

            logger.info(f"Starting bulk download: {file_type} files for {email}")

            # List files
            files = self._list_files(email, file_type, max_files, folder_id)

            if not files:
                return ToolResult(
                    success=False,
                    error=f"No se encontraron archivos de tipo '{file_type}'"
                )

            # Create temp directory for downloads
            with tempfile.TemporaryDirectory() as temp_dir:
                temp_path = Path(temp_dir)

                # Download files
                downloaded = 0
                failed = 0

                for file_info in files:
                    # Pass baseUrl for Google Photos download
                    if self._download_file(
                        email,
                        file_info['id'],
                        file_info['name'],
                        temp_path,
                        base_url=file_info.get('baseUrl')
                    ):
                        downloaded += 1
                    else:
                        failed += 1

                if downloaded == 0:
                    return ToolResult(
                        success=False,
                        error="No se pudo descargar ningún archivo"
                    )

                # Compress
                logger.info(f"Compressing {downloaded} files to {compression_format}...")
                if not self._compress_directory(temp_path, output_path, compression_format):
                    return ToolResult(
                        success=False,
                        error="Error al comprimir archivos"
                    )

            # Success
            file_size_mb = output_path.stat().st_size / (1024 * 1024)

            return ToolResult(
                success=True,
                data={
                    "output_file": str(output_path),
                    "total_files": len(files),
                    "downloaded": downloaded,
                    "failed": failed,
                    "file_size_mb": round(file_size_mb, 2),
                    "compression_format": compression_format
                }
            )

        except Exception as e:
            logger.error(f"Bulk download error: {e}")
            return ToolResult(
                success=False,
                error=f"Error en descarga masiva: {str(e)}"
            )
