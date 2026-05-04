"""Gmail tool with OAuth 2.0 authentication (user-friendly flow)."""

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

# OAuth 2.0 scopes for Gmail
SCOPES = [
    'https://www.googleapis.com/auth/gmail.readonly',
    'https://www.googleapis.com/auth/gmail.send',
    'https://www.googleapis.com/auth/gmail.modify'
]

# Token storage path
TOKEN_DIR = Path.home() / '.jarvis' / 'tokens'
TOKEN_FILE = TOKEN_DIR / 'gmail_token.pickle'
CREDENTIALS_FILE = Path(__file__).parent.parent.parent.parent / 'config' / 'gmail_credentials.json'


class GmailOAuthTool(BaseTool):
    """Tool for Gmail access using OAuth 2.0 (automatic browser flow)."""

    def __init__(self):
        super().__init__()
        self._service = None
        TOKEN_DIR.mkdir(parents=True, exist_ok=True)

    @property
    def name(self) -> str:
        return "gmail_oauth"

    @property
    def description(self) -> str:
        return "Send and read Gmail using OAuth 2.0 (automatic authorization)"

    @property
    def category(self) -> str:
        return "communication"

    @property
    def required_permission(self) -> Permission:
        return Permission.READ  # OAuth handles security, reading is safe

    def parameters(self) -> list[ToolParameter]:
        """Define tool parameters."""
        return [
            ToolParameter(
                name="operation",
                type=ParameterType.STRING,
                description="Operation: 'send', 'read', 'list', or 'search'",
                required=True
            ),
            # For sending
            ToolParameter(
                name="to",
                type=ParameterType.STRING,
                description="Recipient email address",
                required=False
            ),
            ToolParameter(
                name="subject",
                type=ParameterType.STRING,
                description="Email subject",
                required=False
            ),
            ToolParameter(
                name="body",
                type=ParameterType.STRING,
                description="Email body (plain text)",
                required=False
            ),
            # For reading/searching
            ToolParameter(
                name="query",
                type=ParameterType.STRING,
                description="Gmail search query (e.g., 'from:example@gmail.com is:unread')",
                required=False
            ),
            ToolParameter(
                name="max_results",
                type=ParameterType.INTEGER,
                description="Maximum number of emails to fetch",
                required=False,
                default=10
            ),
            ToolParameter(
                name="message_id",
                type=ParameterType.STRING,
                description="Specific message ID to read",
                required=False
            )
        ]

    def _get_credentials(self) -> Credentials | None:
        """
        Get OAuth 2.0 credentials with automatic browser flow.

        Returns:
            Valid credentials or None if authorization fails
        """
        creds = None

        # Load existing token if available
        if TOKEN_FILE.exists():
            try:
                with open(TOKEN_FILE, 'rb') as token:
                    creds = pickle.load(token)
            except Exception as e:
                logger.warning(f"Failed to load saved token: {e}")

        # Refresh expired token or create new one
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                try:
                    creds.refresh(Request())
                    logger.info("Gmail OAuth token refreshed successfully")
                except Exception as e:
                    logger.warning(f"Token refresh failed: {e}, requesting new authorization")
                    creds = None

            # Need new authorization
            if not creds:
                if not CREDENTIALS_FILE.exists():
                    logger.error(f"Gmail credentials file not found: {CREDENTIALS_FILE}")
                    logger.info("Please create config/gmail_credentials.json with OAuth 2.0 credentials")
                    logger.info("See: https://developers.google.com/gmail/api/quickstart/python")
                    return None

                try:
                    flow = InstalledAppFlow.from_client_secrets_file(
                        str(CREDENTIALS_FILE), SCOPES
                    )
                    # This opens the browser automatically for user authorization
                    creds = flow.run_local_server(port=0)
                    logger.info("Gmail OAuth authorization completed successfully")
                except Exception as e:
                    logger.error(f"OAuth authorization failed: {e}")
                    return None

            # Save credentials for future use
            try:
                with open(TOKEN_FILE, 'wb') as token:
                    pickle.dump(creds, token)
                logger.info(f"Gmail token saved to {TOKEN_FILE}")
            except Exception as e:
                logger.warning(f"Failed to save token: {e}")

        return creds

    def _get_service(self):
        """Get Gmail API service (cached)."""
        if self._service is None:
            creds = self._get_credentials()
            if not creds:
                raise RuntimeError("Failed to obtain Gmail OAuth credentials")
            self._service = build('gmail', 'v1', credentials=creds)
        return self._service

    def execute(
        self,
        operation: str,
        to: str | None = None,
        subject: str | None = None,
        body: str | None = None,
        query: str | None = None,
        max_results: int = 10,
        message_id: str | None = None
    ) -> ToolResult:
        """
        Execute Gmail operation with OAuth 2.0.

        Args:
            operation: Operation to perform (send, read, list, search)
            to: Recipient email (for send)
            subject: Email subject (for send)
            body: Email body (for send)
            query: Gmail search query (for search)
            max_results: Max emails to fetch (for list/search)
            message_id: Specific message ID (for read)

        Returns:
            ToolResult with operation outcome
        """
        try:
            service = self._get_service()

            if operation == "send":
                return self._send_email(service, to, subject, body)
            elif operation == "read":
                return self._read_email(service, message_id)
            elif operation == "list":
                return self._list_emails(service, max_results)
            elif operation == "search":
                return self._search_emails(service, query, max_results)
            else:
                return ToolResult(
                    success=False,
                    error=f"Unknown operation: {operation}"
                )

        except RuntimeError as e:
            return ToolResult(
                success=False,
                error=str(e),
                metadata={
                    "hint": "Run this command again to re-authorize with Google"
                }
            )
        except Exception as e:
            logger.error(f"Gmail operation failed: {e}", exc_info=True)
            return ToolResult(
                success=False,
                error=f"Gmail operation failed: {str(e)}"
            )

    def _send_email(
        self,
        service,
        to: str | None,
        subject: str | None,
        body: str | None
    ) -> ToolResult:
        """Send email via Gmail API."""
        if not all([to, subject, body]):
            return ToolResult(
                success=False,
                error="Missing required parameters: to, subject, body"
            )

        import base64
        from email.mime.text import MIMEText

        try:
            # Create message
            message = MIMEText(body)
            message['to'] = to
            message['subject'] = subject

            # Encode and send
            raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
            result = service.users().messages().send(
                userId='me',
                body={'raw': raw}
            ).execute()

            return ToolResult(
                success=True,
                data={
                    "message": f"Email sent successfully to {to}",
                    "message_id": result['id'],
                    "to": to,
                    "subject": subject,
                    "timestamp": datetime.now().isoformat()
                }
            )

        except Exception as e:
            logger.error(f"Failed to send email: {e}")
            return ToolResult(
                success=False,
                error=f"Failed to send email: {str(e)}"
            )

    def _read_email(self, service, message_id: str | None) -> ToolResult:
        """Read specific email by ID."""
        if not message_id:
            return ToolResult(
                success=False,
                error="Missing required parameter: message_id"
            )

        try:
            message = service.users().messages().get(
                userId='me',
                id=message_id,
                format='full'
            ).execute()

            # Extract headers
            headers = message['payload']['headers']
            subject = next((h['value'] for h in headers if h['name'] == 'Subject'), '')
            from_addr = next((h['value'] for h in headers if h['name'] == 'From'), '')
            date = next((h['value'] for h in headers if h['name'] == 'Date'), '')

            # Extract body (simplified - handles plain text)
            body_text = ""
            if 'parts' in message['payload']:
                for part in message['payload']['parts']:
                    if part['mimeType'] == 'text/plain':
                        import base64
                        body_text = base64.urlsafe_b64decode(
                            part['body']['data']
                        ).decode('utf-8')
                        break
            elif 'body' in message['payload'] and 'data' in message['payload']['body']:
                import base64
                body_text = base64.urlsafe_b64decode(
                    message['payload']['body']['data']
                ).decode('utf-8')

            return ToolResult(
                success=True,
                data={
                    "message": f"Email {message_id} retrieved successfully",
                    "message_id": message_id,
                    "from": from_addr,
                    "subject": subject,
                    "date": date,
                    "body": body_text[:1000] + ("..." if len(body_text) > 1000 else ""),
                    "body_length": len(body_text)
                }
            )

        except Exception as e:
            logger.error(f"Failed to read email: {e}")
            return ToolResult(
                success=False,
                error=f"Failed to read email: {str(e)}"
            )

    def _list_emails(self, service, max_results: int) -> ToolResult:
        """List recent emails."""
        try:
            results = service.users().messages().list(
                userId='me',
                maxResults=max_results,
                labelIds=['INBOX']
            ).execute()

            messages = results.get('messages', [])
            email_list = []

            for msg in messages:
                # Get full message for headers
                message = service.users().messages().get(
                    userId='me',
                    id=msg['id'],
                    format='metadata',
                    metadataHeaders=['From', 'Subject', 'Date']
                ).execute()

                headers = message['payload']['headers']
                email_list.append({
                    "id": msg['id'],
                    "from": next((h['value'] for h in headers if h['name'] == 'From'), ''),
                    "subject": next((h['value'] for h in headers if h['name'] == 'Subject'), ''),
                    "date": next((h['value'] for h in headers if h['name'] == 'Date'), '')
                })

            return ToolResult(
                success=True,
                data={
                    "message": f"Retrieved {len(email_list)} email(s)",
                    "count": len(email_list),
                    "emails": email_list
                }
            )

        except Exception as e:
            logger.error(f"Failed to list emails: {e}")
            return ToolResult(
                success=False,
                error=f"Failed to list emails: {str(e)}"
            )

    def _search_emails(
        self,
        service,
        query: str | None,
        max_results: int
    ) -> ToolResult:
        """Search emails by query."""
        if not query:
            return ToolResult(
                success=False,
                error="Missing required parameter: query"
            )

        try:
            results = service.users().messages().list(
                userId='me',
                q=query,
                maxResults=max_results
            ).execute()

            messages = results.get('messages', [])
            email_list = []

            for msg in messages:
                message = service.users().messages().get(
                    userId='me',
                    id=msg['id'],
                    format='metadata',
                    metadataHeaders=['From', 'Subject', 'Date']
                ).execute()

                headers = message['payload']['headers']
                email_list.append({
                    "id": msg['id'],
                    "from": next((h['value'] for h in headers if h['name'] == 'From'), ''),
                    "subject": next((h['value'] for h in headers if h['name'] == 'Subject'), ''),
                    "date": next((h['value'] for h in headers if h['name'] == 'Date'), '')
                })

            return ToolResult(
                success=True,
                data={
                    "message": f"Found {len(email_list)} email(s) matching '{query}'",
                    "count": len(email_list),
                    "query": query,
                    "emails": email_list
                }
            )

        except Exception as e:
            logger.error(f"Gmail search failed: {e}")
            return ToolResult(
                success=False,
                error=f"Gmail search failed: {str(e)}"
            )
