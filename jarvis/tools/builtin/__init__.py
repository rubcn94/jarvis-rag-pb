"""Built-in tools for JARVIS."""

from .application_tools import (
    CloseApplicationTool,
    OpenApplicationTool,
    OpenClaudeCodeTool,
    OpenConsoleTool,
    OpenDirectoryTool,
)
from .calendar_tool import CalendarTool
from .clipboard_tool import ClipboardTool
from .directory_search_tool import FindDirectoryTool
from .email_tool import EmailTool
from .file_open_tool import OpenFileTool
from .gmail_tool_auto import GmailAutoTool
from .gmail_cleaner_tool import GmailCleanerTool
from .file_tools import GetFileInfoTool, ListDirectoryTool, ReadFileTool
from .git_tools import GitCommitTool, GitStatusTool, GitUpdateTool
from .pattern_learning_tool import PatternLearningTool
from .rag_tools import (
    DeleteRAGDocTool,
    IngestDocumentTool,
    ListRAGDocsTool,
    RAGStatsTool,
    SearchRAGTool,
)
from .search_tools import HybridSearchTool, SearchContentTool, SearchFilesTool
from .smart_launcher_tool import SmartLauncherTool
from .youtube_subtitle_tool import YouTubeSubtitleTool
from .drive_bulk_download_tool import DriveBulkDownloadTool

# Optional tools — guarded to avoid import errors when heavy deps are missing.
try:
    from .system_tools import GetProcessInfoTool, ProcessListTool, SystemInfoTool
except ImportError:
    SystemInfoTool = None  # type: ignore[assignment,misc]
    ProcessListTool = None  # type: ignore[assignment,misc]
    GetProcessInfoTool = None  # type: ignore[assignment,misc]

try:
    from .screenshot_tool import ScreenshotTool
except ImportError:
    ScreenshotTool = None  # type: ignore[assignment,misc]

try:
    from .web_browser_tool import WebBrowserTool
except ImportError:
    WebBrowserTool = None  # type: ignore[assignment,misc]

__all__ = [
    'ReadFileTool',
    'ListDirectoryTool',
    'GetFileInfoTool',
    'OpenFileTool',
    'SystemInfoTool',
    'ProcessListTool',
    'GetProcessInfoTool',
    'SearchFilesTool',
    'SearchContentTool',
    'HybridSearchTool',
    'OpenApplicationTool',
    'CloseApplicationTool',
    'OpenDirectoryTool',
    'OpenClaudeCodeTool',
    'OpenConsoleTool',
    'SmartLauncherTool',
    'GitCommitTool',
    'GitStatusTool',
    'GitUpdateTool',
    'FindDirectoryTool',
    'PatternLearningTool',
    'ClipboardTool',
    'WebBrowserTool',
    'EmailTool',
    'CalendarTool',
    'ScreenshotTool',
    'IngestDocumentTool',
    'SearchRAGTool',
    'ListRAGDocsTool',
    'DeleteRAGDocTool',
    'RAGStatsTool',
    'YouTubeSubtitleTool',
    'GmailAutoTool',
    'GmailCleanerTool',
    'DriveBulkDownloadTool',
]
