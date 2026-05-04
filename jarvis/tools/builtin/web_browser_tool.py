"""Web browser automation tool for JARVIS."""

import logging
import webbrowser
from urllib.parse import quote_plus

import requests
from bs4 import BeautifulSoup

from ...security.security_manager import Permission
from ..base_tool import BaseTool
from ..tool_registry import ParameterType, ToolParameter, ToolResult

logger = logging.getLogger(__name__)


class WebBrowserTool(BaseTool):
    """Tool for web browsing operations (search, navigate, fetch content)."""

    # Search engine URLs
    SEARCH_ENGINES = {
        "google": "https://www.google.com/search?q={}",
        "duckduckgo": "https://duckduckgo.com/?q={}",
        "bing": "https://www.bing.com/search?q={}",
        "ecosia": "https://www.ecosia.org/search?q={}",
    }

    @property
    def name(self) -> str:
        return "web_browser"

    @property
    def description(self) -> str:
        return "Search the web, navigate to URLs, and fetch webpage content"

    @property
    def category(self) -> str:
        return "web"

    @property
    def required_permission(self) -> Permission:
        return Permission.READ  # Read permission for fetching content

    def parameters(self) -> list[ToolParameter]:
        """Define tool parameters."""
        return [
            ToolParameter(
                name="operation",
                param_type=ParameterType.STRING,
                description="Operation to perform: search, navigate, or fetch",
                required=True,
                choices=["search", "navigate", "fetch"]
            ),
            ToolParameter(
                name="query",
                param_type=ParameterType.STRING,
                description="Search query (for search operation)",
                required=False
            ),
            ToolParameter(
                name="url",
                param_type=ParameterType.STRING,
                description="URL to navigate or fetch",
                required=False
            ),
            ToolParameter(
                name="engine",
                param_type=ParameterType.STRING,
                description="Search engine to use (google, duckduckgo, bing, ecosia)",
                required=False,
                default="google"
            ),
            ToolParameter(
                name="browser",
                param_type=ParameterType.STRING,
                description="Preferred browser (default uses system default)",
                required=False,
                default="default"
            ),
            ToolParameter(
                name="extract_text",
                param_type=ParameterType.BOOLEAN,
                description="Extract text content from webpage (for fetch)",
                required=False,
                default=True
            ),
            ToolParameter(
                name="max_length",
                param_type=ParameterType.INTEGER,
                description="Maximum text length to extract",
                required=False,
                default=5000
            )
        ]

    def execute(
        self,
        operation: str,
        query: str | None = None,
        url: str | None = None,
        engine: str = "google",
        browser: str = "default",
        extract_text: bool = True,
        max_length: int = 5000
    ) -> ToolResult:
        """
        Execute web browser operation.

        Args:
            operation: Operation to perform (search, navigate, fetch)
            query: Search query
            url: URL to navigate or fetch
            engine: Search engine to use
            browser: Preferred browser
            extract_text: Extract text content
            max_length: Maximum text length

        Returns:
            ToolResult with operation outcome
        """
        try:
            if operation == "search":
                return self._search_web(query, engine, browser)
            elif operation == "navigate":
                return self._navigate_url(url, browser)
            elif operation == "fetch":
                return self._fetch_content(url, extract_text, max_length)
            else:
                return ToolResult(
                    success=False,
                    error=f"Unknown operation: {operation}"
                )

        except Exception as e:
            logger.error(f"Web browser operation failed: {e}", exc_info=True)
            return ToolResult(
                success=False,
                error=f"Web browser operation failed: {str(e)}"
            )

    def _search_web(
        self,
        query: str | None,
        engine: str,
        browser: str
    ) -> ToolResult:
        """Perform web search."""
        if not query:
            return ToolResult(
                success=False,
                error="Search query is required"
            )

        # Get search engine URL
        search_url_template = self.SEARCH_ENGINES.get(engine)
        if not search_url_template:
            return ToolResult(
                success=False,
                error=f"Unknown search engine: {engine}"
            )

        # Build search URL
        encoded_query = quote_plus(query)
        search_url = search_url_template.format(encoded_query)

        # Open in browser
        try:
            if browser != "default":
                # Try to use specific browser
                browser_controller = self._get_browser_controller(browser)
                if browser_controller:
                    browser_controller.open(search_url)
                else:
                    webbrowser.open(search_url)
            else:
                webbrowser.open(search_url)

            return ToolResult(
                success=True,
                data={
                    "query": query,
                    "engine": engine,
                    "url": search_url,
                    "browser": browser,
                    "message": f"Opened search for '{query}' in {engine}"
                }
            )

        except Exception as e:
            logger.error(f"Failed to open search: {e}")
            return ToolResult(
                success=False,
                error=f"Failed to open search: {str(e)}"
            )

    def _navigate_url(
        self,
        url: str | None,
        browser: str
    ) -> ToolResult:
        """Navigate to URL."""
        if not url:
            return ToolResult(
                success=False,
                error="URL is required"
            )

        # Ensure URL has protocol
        if not url.startswith(('http://', 'https://')):
            url = 'https://' + url

        try:
            if browser != "default":
                browser_controller = self._get_browser_controller(browser)
                if browser_controller:
                    browser_controller.open(url)
                else:
                    webbrowser.open(url)
            else:
                webbrowser.open(url)

            return ToolResult(
                success=True,
                data={
                    "url": url,
                    "browser": browser,
                    "message": f"Opened {url} in browser"
                }
            )

        except Exception as e:
            logger.error(f"Failed to navigate: {e}")
            return ToolResult(
                success=False,
                error=f"Failed to navigate: {str(e)}"
            )

    def _fetch_content(
        self,
        url: str | None,
        extract_text: bool,
        max_length: int
    ) -> ToolResult:
        """Fetch webpage content."""
        if not url:
            return ToolResult(
                success=False,
                error="URL is required"
            )

        # Ensure URL has protocol
        if not url.startswith(('http://', 'https://')):
            url = 'https://' + url

        try:
            # Fetch page
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            response = requests.get(url, headers=headers, timeout=10)
            response.raise_for_status()

            data = {
                "url": url,
                "status_code": response.status_code,
                "content_type": response.headers.get('Content-Type', 'unknown')
            }

            if extract_text:
                # Parse HTML and extract text
                soup = BeautifulSoup(response.content, 'html.parser')

                # Remove script and style elements
                for script in soup(["script", "style"]):
                    script.decompose()

                # Get text
                text = soup.get_text()

                # Clean up
                lines = (line.strip() for line in text.splitlines())
                chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
                text = ' '.join(chunk for chunk in chunks if chunk)

                # Truncate if needed
                if len(text) > max_length:
                    text = text[:max_length] + "..."

                data["text"] = text
                data["text_length"] = len(text)

                # Extract title
                title = soup.find('title')
                if title:
                    data["title"] = title.string
            else:
                # Return raw HTML (truncated)
                html = response.text
                if len(html) > max_length:
                    html = html[:max_length] + "..."
                data["html"] = html
                data["html_length"] = len(html)

            data["message"] = f"Fetched content from {url}"
            return ToolResult(
                success=True,
                data=data
            )

        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to fetch content: {e}")
            return ToolResult(
                success=False,
                error=f"Failed to fetch content: {str(e)}"
            )
        except Exception as e:
            logger.error(f"Error processing content: {e}", exc_info=True)
            return ToolResult(
                success=False,
                error=f"Error processing content: {str(e)}"
            )

    def _get_browser_controller(self, browser_name: str):
        """Get browser controller for specific browser."""
        try:
            if browser_name == "chrome":
                return webbrowser.get('chrome')
            elif browser_name == "firefox":
                return webbrowser.get('firefox')
            elif browser_name == "brave":
                # Brave uses Chrome protocol
                return webbrowser.get('chrome')
            elif browser_name == "edge":
                return webbrowser.get('edge')
        except webbrowser.Error:
            return None
        return None
