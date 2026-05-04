"""Web scraping module for HTML content extraction."""
import time
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup


class WebScraper:
    """Web scraper for extracting clean text from URLs."""

    def __init__(self, timeout: int = 10):
        """Initialize web scraper.

        Args:
            timeout: Request timeout in seconds
        """
        self.timeout = timeout
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }

    def fetch_url(self, url: str) -> dict[str, any]:
        """Fetch content from URL.

        Args:
            url: URL to fetch

        Returns:
            Dictionary with status, content, and metadata
        """
        try:
            response = requests.get(url, headers=self.headers, timeout=self.timeout)
            response.raise_for_status()

            return {
                'success': True,
                'html': response.text,
                'status_code': response.status_code,
                'url': response.url,
                'content_type': response.headers.get('content-type', '')
            }
        except requests.exceptions.RequestException as e:
            return {
                'success': False,
                'error': str(e),
                'url': url
            }

    def extract_text(
        self,
        html: str,
        remove_scripts: bool = True,
        remove_styles: bool = True,
        remove_nav: bool = True
    ) -> dict[str, str]:
        """Extract clean text from HTML.

        Args:
            html: HTML content
            remove_scripts: Remove script tags
            remove_styles: Remove style tags
            remove_nav: Remove navigation elements

        Returns:
            Dictionary with extracted text and title
        """
        soup = BeautifulSoup(html, 'html.parser')

        # Extract title
        title = soup.title.string if soup.title else "Sin título"

        # Remove unwanted elements
        elements_to_remove = []

        if remove_scripts:
            elements_to_remove.extend(['script', 'noscript'])

        if remove_styles:
            elements_to_remove.extend(['style', 'link'])

        if remove_nav:
            elements_to_remove.extend(['nav', 'header', 'footer', 'aside'])

        for tag in elements_to_remove:
            for element in soup.find_all(tag):
                element.decompose()

        # Remove comments
        for comment in soup.find_all(string=lambda text: isinstance(text, str) and '<!--' in text):
            comment.extract()

        # Extract text
        text = soup.get_text(separator='\n', strip=True)

        # Clean up whitespace
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        clean_text = '\n'.join(lines)

        return {
            'title': title,
            'text': clean_text,
            'length': len(clean_text)
        }

    def scrape(
        self,
        url: str,
        clean: bool = True,
        save_temp: bool = False
    ) -> dict[str, any]:
        """Complete scraping pipeline.

        Args:
            url: URL to scrape
            clean: Remove scripts, styles, and nav elements
            save_temp: Save temporary HTML file

        Returns:
            Dictionary with scraping results
        """
        # Fetch URL
        fetch_result = self.fetch_url(url)

        if not fetch_result['success']:
            return fetch_result

        # Extract text
        extraction = self.extract_text(
            fetch_result['html'],
            remove_scripts=clean,
            remove_styles=clean,
            remove_nav=clean
        )

        # Get domain for filename
        parsed_url = urlparse(url)
        domain = parsed_url.netloc.replace('www.', '')

        result = {
            'success': True,
            'url': url,
            'title': extraction['title'],
            'text': extraction['text'],
            'length': extraction['length'],
            'domain': domain,
            'status_code': fetch_result['status_code']
        }

        # Save temp file if requested
        if save_temp:
            filename = f"temp_{domain}_{int(time.time())}.txt"
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(f"URL: {url}\n")
                f.write(f"Título: {extraction['title']}\n")
                f.write(f"{'='*50}\n\n")
                f.write(extraction['text'])
            result['temp_file'] = filename

        return result

    def get_preview(self, url: str, max_chars: int = 500) -> str:
        """Get a preview of the scraped content.

        Args:
            url: URL to scrape
            max_chars: Maximum characters for preview

        Returns:
            Preview string
        """
        result = self.scrape(url, clean=True)

        if not result['success']:
            return f"❌ Error: {result.get('error', 'Unknown error')}"

        preview = f"✅ {result['title']}\n"
        preview += f"📏 Longitud: {result['length']:,} caracteres\n"
        preview += f"🌐 Dominio: {result['domain']}\n"
        preview += "\n--- Preview ---\n"
        preview += result['text'][:max_chars]

        if result['length'] > max_chars:
            preview += f"\n\n... ({result['length'] - max_chars} caracteres más)"

        return preview
