"""JARVIS MCP Servers — Phase 2.

Each sub-module is a standalone MCP server executable that wraps a group of
JARVIS tools and speaks the Model Context Protocol over stdio.

Entry points (via `python -m jarvis.mcp_servers.<name>`):
    file_tools_server    — ReadFileTool, ListDirectoryTool, GetFileInfoTool, FindDirectoryTool
    system_tools_server  — SystemInfoTool, ProcessListTool, GetProcessInfoTool
    git_tools_server     — GitStatusTool, GitCommitTool, GitUpdateTool
    rag_tools_server     — IngestDocumentTool, SearchRAGTool, ListRAGDocsTool, RAGStatsTool
    web_tools_server     — WebBrowserTool, EmailTool, CalendarTool, ScreenshotTool
"""
