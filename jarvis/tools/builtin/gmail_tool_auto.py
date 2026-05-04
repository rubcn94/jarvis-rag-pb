"""Gmail tool using automatic OAuth (for JARVIS orchestrator)."""

import logging

from ...security.security_manager import Permission
from ..base_tool import BaseTool
from ..tool_registry import ParameterType, ToolParameter, ToolResult

logger = logging.getLogger(__name__)

# Gmail API endpoints
GMAIL_API_BASE = "https://gmail.googleapis.com/gmail/v1"
GMAIL_MESSAGES_ENDPOINT = f"{GMAIL_API_BASE}/users/me/messages"
GMAIL_SEND_ENDPOINT = f"{GMAIL_API_BASE}/users/me/messages/send"


class GmailAutoTool(BaseTool):
    """Gmail operations using automatic OAuth 2.0."""

    @property
    def name(self) -> str:
        return "gmail"

    @property
    def description(self) -> str:
        return "Read, search, and send emails using Gmail (automatic OAuth)"

    @property
    def category(self) -> str:
        return "communication"

    @property
    def required_permission(self) -> Permission:
        return Permission.READ  # OAuth handles security

    def parameters(self) -> list[ToolParameter]:
        """Define tool parameters."""
        return [
            ToolParameter(
                name="operation",
                type=ParameterType.STRING,
                description="Operation: 'list' (recent emails), 'search' (by query), 'read' (specific email), 'send' (new email), 'delete' (delete emails)",
                required=True
            ),
            ToolParameter(
                name="query",
                type=ParameterType.STRING,
                description="Search query (e.g., 'from:example@gmail.com is:unread')",
                required=False
            ),
            ToolParameter(
                name="max_results",
                type=ParameterType.INTEGER,
                description="Maximum number of emails to return",
                required=False,
                default=10
            ),
            ToolParameter(
                name="message_id",
                type=ParameterType.STRING,
                description="Specific message ID to read",
                required=False
            ),
            ToolParameter(
                name="to",
                type=ParameterType.STRING,
                description="Recipient email address (for send)",
                required=False
            ),
            ToolParameter(
                name="subject",
                type=ParameterType.STRING,
                description="Email subject (for send)",
                required=False
            ),
            ToolParameter(
                name="body",
                type=ParameterType.STRING,
                description="Email body (for send)",
                required=False
            )
        ]

    def execute(
        self,
        operation: str,
        query: str | None = None,
        max_results: int = 10,
        message_id: str | None = None,
        to: str | None = None,
        subject: str | None = None,
        body: str | None = None
    ) -> ToolResult:
        """Execute Gmail operation."""
        try:
            from .google_auto_oauth import GoogleAutoOAuth
            import requests

            # Get OAuth token
            oauth = GoogleAutoOAuth()
            token_data = oauth.get_token()

            if not token_data:
                return ToolResult(
                    success=False,
                    error="No se pudo obtener autorización de Google.\n\n"
                          "Ejecuta la app y haz clic en 'Conectar Google' primero."
                )

            access_token = token_data['access_token']
            headers = {'Authorization': f"Bearer {access_token}"}

            if operation == "list":
                return self._list_emails(headers, max_results)
            elif operation == "search":
                return self._search_emails(headers, query, max_results)
            elif operation == "read":
                return self._read_email(headers, message_id)
            elif operation == "send":
                return self._send_email(headers, to, subject, body)
            elif operation == "delete":
                return self._delete_emails(headers, query, max_results)
            else:
                return ToolResult(
                    success=False,
                    error=f"Operación desconocida: {operation}"
                )

        except Exception as e:
            logger.error(f"Gmail operation failed: {e}", exc_info=True)
            return ToolResult(
                success=False,
                error=f"Error al acceder a Gmail: {str(e)}"
            )

    def _list_emails(self, headers, max_results):
        """List recent emails."""
        import requests

        try:
            response = requests.get(
                GMAIL_MESSAGES_ENDPOINT,
                headers=headers,
                params={'maxResults': max_results, 'labelIds': 'INBOX'},
                timeout=10
            )

            if response.status_code != 200:
                return ToolResult(
                    success=False,
                    error=f"Gmail API error: {response.text}"
                )

            messages = response.json().get('messages', [])
            email_list = []

            for msg in messages[:max_results]:
                # Get message details
                msg_response = requests.get(
                    f'{GMAIL_MESSAGES_ENDPOINT}/{msg["id"]}',
                    headers=headers,
                    params={'format': 'metadata', 'metadataHeaders': ['From', 'Subject', 'Date']},
                    timeout=10
                )

                if msg_response.status_code == 200:
                    msg_data = msg_response.json()
                    headers_list = msg_data['payload']['headers']

                    email_list.append({
                        "id": msg['id'],
                        "from": next((h['value'] for h in headers_list if h['name'] == 'From'), ''),
                        "subject": next((h['value'] for h in headers_list if h['name'] == 'Subject'), ''),
                        "date": next((h['value'] for h in headers_list if h['name'] == 'Date'), '')
                    })

            return ToolResult(
                success=True,
                data={
                    "message": f"Encontrados {len(email_list)} emails recientes",
                    "count": len(email_list),
                    "emails": email_list
                }
            )

        except Exception as e:
            logger.error(f"List emails failed: {e}")
            return ToolResult(success=False, error=str(e))

    def _search_emails(self, headers, query, max_results):
        """Search emails by query."""
        import requests

        if not query:
            return ToolResult(
                success=False,
                error="Se requiere un query para buscar (ej: 'from:github.com is:unread')"
            )

        try:
            response = requests.get(
                GMAIL_MESSAGES_ENDPOINT,
                headers=headers,
                params={'maxResults': max_results, 'q': query},
                timeout=10
            )

            if response.status_code != 200:
                return ToolResult(
                    success=False,
                    error=f"Gmail API error: {response.text}"
                )

            messages = response.json().get('messages', [])
            email_list = []

            for msg in messages:
                msg_response = requests.get(
                    f'{GMAIL_MESSAGES_ENDPOINT}/{msg["id"]}',
                    headers=headers,
                    params={'format': 'metadata', 'metadataHeaders': ['From', 'Subject', 'Date']},
                    timeout=10
                )

                if msg_response.status_code == 200:
                    msg_data = msg_response.json()
                    headers_list = msg_data['payload']['headers']

                    email_list.append({
                        "id": msg['id'],
                        "from": next((h['value'] for h in headers_list if h['name'] == 'From'), ''),
                        "subject": next((h['value'] for h in headers_list if h['name'] == 'Subject'), ''),
                        "date": next((h['value'] for h in headers_list if h['name'] == 'Date'), '')
                    })

            return ToolResult(
                success=True,
                data={
                    "message": f"Encontrados {len(email_list)} emails con query '{query}'",
                    "count": len(email_list),
                    "query": query,
                    "emails": email_list
                }
            )

        except Exception as e:
            logger.error(f"Search emails failed: {e}")
            return ToolResult(success=False, error=str(e))

    def _read_email(self, headers, message_id):
        """Read specific email."""
        import requests
        import base64

        if not message_id:
            return ToolResult(
                success=False,
                error="Se requiere message_id para leer un email"
            )

        try:
            response = requests.get(
                f'{GMAIL_MESSAGES_ENDPOINT}/{message_id}',
                headers=headers,
                params={'format': 'full'},
                timeout=10
            )

            if response.status_code != 200:
                return ToolResult(
                    success=False,
                    error=f"Gmail API error: {response.text}"
                )

            msg_data = response.json()
            headers_list = msg_data['payload']['headers']

            # Extract body
            body_text = ""
            payload = msg_data['payload']

            if 'parts' in payload:
                for part in payload['parts']:
                    if part['mimeType'] == 'text/plain' and 'data' in part['body']:
                        body_text = base64.urlsafe_b64decode(part['body']['data']).decode('utf-8')
                        break
            elif 'body' in payload and 'data' in payload['body']:
                body_text = base64.urlsafe_b64decode(payload['body']['data']).decode('utf-8')

            return ToolResult(
                success=True,
                data={
                    "message": f"Email {message_id} leído",
                    "message_id": message_id,
                    "from": next((h['value'] for h in headers_list if h['name'] == 'From'), ''),
                    "subject": next((h['value'] for h in headers_list if h['name'] == 'Subject'), ''),
                    "date": next((h['value'] for h in headers_list if h['name'] == 'Date'), ''),
                    "body": body_text[:1000] + ("..." if len(body_text) > 1000 else ""),
                    "body_length": len(body_text)
                }
            )

        except Exception as e:
            logger.error(f"Read email failed: {e}")
            return ToolResult(success=False, error=str(e))

    def _send_email(self, headers, to, subject, body):
        """Send email."""
        import requests
        import base64
        from email.mime.text import MIMEText

        if not all([to, subject, body]):
            return ToolResult(
                success=False,
                error="Se requieren 'to', 'subject' y 'body' para enviar un email"
            )

        try:
            message = MIMEText(body)
            message['to'] = to
            message['subject'] = subject

            raw = base64.urlsafe_b64encode(message.as_bytes()).decode()

            response = requests.post(
                GMAIL_SEND_ENDPOINT,
                headers=headers,
                json={'raw': raw},
                timeout=10
            )

            if response.status_code != 200:
                return ToolResult(
                    success=False,
                    error=f"Gmail API error: {response.text}"
                )

            result = response.json()

            return ToolResult(
                success=True,
                data={
                    "message": f"Email enviado a {to}",
                    "message_id": result['id'],
                    "to": to,
                    "subject": subject
                }
            )

        except Exception as e:
            logger.error(f"Send email failed: {e}")
            return ToolResult(success=False, error=str(e))

    def _delete_emails(self, headers, query, max_results):
        """Delete emails matching query or most recent emails."""
        import requests

        try:
            # First, get the emails to delete
            params = {'maxResults': max_results}

            # If query provided, use it; otherwise get recent emails
            if query:
                params['q'] = query
            else:
                params['labelIds'] = 'INBOX'

            response = requests.get(
                GMAIL_MESSAGES_ENDPOINT,
                headers=headers,
                params=params,
                timeout=10
            )

            if response.status_code != 200:
                return ToolResult(
                    success=False,
                    error=f"Gmail API error: {response.text}"
                )

            messages = response.json().get('messages', [])

            if not messages:
                return ToolResult(
                    success=True,
                    data={
                        "message": "No hay emails para borrar",
                        "deleted_count": 0
                    }
                )

            # Delete each message (move to trash)
            deleted_count = 0
            failed_count = 0

            for msg in messages:
                msg_id = msg['id']

                # Move to trash (not permanent delete)
                delete_response = requests.post(
                    f'{GMAIL_MESSAGES_ENDPOINT}/{msg_id}/trash',
                    headers=headers,
                    timeout=10
                )

                if delete_response.status_code == 200:
                    deleted_count += 1
                else:
                    failed_count += 1
                    logger.warning(f"Failed to delete message {msg_id}: {delete_response.text}")

            return ToolResult(
                success=True,
                data={
                    "message": f"Borrados {deleted_count} emails (movidos a papelera)",
                    "deleted_count": deleted_count,
                    "failed_count": failed_count,
                    "total_found": len(messages)
                }
            )

        except Exception as e:
            logger.error(f"Delete emails failed: {e}")
            return ToolResult(success=False, error=str(e))
