"""Email management tool for JARVIS."""

import email
import imaplib
import logging
import smtplib
from datetime import datetime
from email.header import decode_header
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from ...security.security_manager import Permission
from ..base_tool import BaseTool
from ..tool_registry import ParameterType, ToolParameter, ToolResult

logger = logging.getLogger(__name__)


class EmailTool(BaseTool):
    """Tool for sending and reading emails via SMTP/IMAP."""

    @property
    def name(self) -> str:
        return "email"

    @property
    def description(self) -> str:
        return "Send and read emails using SMTP/IMAP protocols"

    @property
    def category(self) -> str:
        return "communication"

    @property
    def required_permission(self) -> Permission:
        return Permission.EXECUTE  # Email operations require elevated permissions

    def parameters(self) -> list[ToolParameter]:
        """Define tool parameters."""
        return [
            ToolParameter(
                name="operation",
                type=ParameterType.STRING,
                description="Operation to perform: 'send', 'read', or 'list'",
                required=True
            ),
            # SMTP parameters (for sending)
            ToolParameter(
                name="smtp_server",
                type=ParameterType.STRING,
                description="SMTP server address (e.g., smtp.gmail.com)",
                required=False
            ),
            ToolParameter(
                name="smtp_port",
                type=ParameterType.INTEGER,
                description="SMTP port (usually 587 for TLS)",
                required=False,
                default=587
            ),
            ToolParameter(
                name="username",
                type=ParameterType.STRING,
                description="Email account username",
                required=False
            ),
            ToolParameter(
                name="password",
                type=ParameterType.STRING,
                description="Email account password or app password",
                required=False
            ),
            # Email content (for sending)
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
                description="Email body text",
                required=False
            ),
            ToolParameter(
                name="html",
                type=ParameterType.BOOLEAN,
                description="Send as HTML email",
                required=False,
                default=False
            ),
            # IMAP parameters (for reading)
            ToolParameter(
                name="imap_server",
                type=ParameterType.STRING,
                description="IMAP server address (e.g., imap.gmail.com)",
                required=False
            ),
            ToolParameter(
                name="imap_port",
                type=ParameterType.INTEGER,
                description="IMAP port (usually 993 for SSL)",
                required=False,
                default=993
            ),
            ToolParameter(
                name="folder",
                type=ParameterType.STRING,
                description="Mail folder to read from",
                required=False,
                default="INBOX"
            ),
            ToolParameter(
                name="max_emails",
                type=ParameterType.INTEGER,
                description="Maximum number of emails to fetch",
                required=False,
                default=10
            ),
            ToolParameter(
                name="unread_only",
                type=ParameterType.BOOLEAN,
                description="Only fetch unread emails",
                required=False,
                default=False
            ),
            ToolParameter(
                name="email_id",
                type=ParameterType.STRING,
                description="Specific email ID to read",
                required=False
            )
        ]

    def execute(
        self,
        operation: str,
        smtp_server: str | None = None,
        smtp_port: int = 587,
        username: str | None = None,
        password: str | None = None,
        to: str | None = None,
        subject: str | None = None,
        body: str | None = None,
        html: bool = False,
        imap_server: str | None = None,
        imap_port: int = 993,
        folder: str = "INBOX",
        max_emails: int = 10,
        unread_only: bool = False,
        email_id: str | None = None
    ) -> ToolResult:
        """
        Execute email operation.

        Args:
            operation: Operation to perform (send, read, list)
            smtp_server: SMTP server address
            smtp_port: SMTP port
            username: Email username
            password: Email password
            to: Recipient address
            subject: Email subject
            body: Email body
            html: Send as HTML
            imap_server: IMAP server address
            imap_port: IMAP port
            folder: Mail folder
            max_emails: Max emails to fetch
            unread_only: Only unread emails
            email_id: Specific email ID

        Returns:
            ToolResult with operation outcome
        """
        try:
            if operation == "send":
                return self._send_email(
                    smtp_server, smtp_port, username, password,
                    to, subject, body, html
                )
            elif operation == "read":
                return self._read_email(
                    imap_server, imap_port, username, password,
                    folder, email_id
                )
            elif operation == "list":
                return self._list_emails(
                    imap_server, imap_port, username, password,
                    folder, max_emails, unread_only
                )
            else:
                return ToolResult(
                    success=False,
                    error=f"Unknown operation: {operation}"
                )

        except Exception as e:
            logger.error(f"Email operation failed: {e}", exc_info=True)
            return ToolResult(
                success=False,
                error=f"Email operation failed: {str(e)}"
            )

    def _send_email(
        self,
        smtp_server: str | None,
        smtp_port: int,
        username: str | None,
        password: str | None,
        to: str | None,
        subject: str | None,
        body: str | None,
        html: bool
    ) -> ToolResult:
        """Send an email via SMTP."""
        # Validate required parameters
        if not all([smtp_server, username, password, to, subject, body]):
            return ToolResult(
                success=False,
                error="Missing required parameters for sending email"
            )

        try:
            # Create message
            msg = MIMEMultipart('alternative')
            msg['From'] = username
            msg['To'] = to
            msg['Subject'] = subject

            # Attach body
            if html:
                part = MIMEText(body, 'html')
            else:
                part = MIMEText(body, 'plain')
            msg.attach(part)

            # Connect and send
            with smtplib.SMTP(smtp_server, smtp_port) as server:
                server.starttls()
                server.login(username, password)
                server.send_message(msg)

            return ToolResult(
                success=True,
                data={
                    "message": f"Email sent successfully to {to}",
                    "to": to,
                    "subject": subject,
                    "timestamp": datetime.now().isoformat()
                }
            )

        except smtplib.SMTPAuthenticationError:
            return ToolResult(
                success=False,
                error="Authentication failed. Check username/password or enable app passwords."
            )
        except smtplib.SMTPException as e:
            logger.error(f"SMTP error: {e}")
            return ToolResult(
                success=False,
                error=f"SMTP error: {str(e)}"
            )
        except Exception as e:
            logger.error(f"Failed to send email: {e}", exc_info=True)
            return ToolResult(
                success=False,
                error=f"Failed to send email: {str(e)}"
            )

    def _read_email(
        self,
        imap_server: str | None,
        imap_port: int,
        username: str | None,
        password: str | None,
        folder: str,
        email_id: str | None
    ) -> ToolResult:
        """Read a specific email via IMAP."""
        if not all([imap_server, username, password, email_id]):
            return ToolResult(
                success=False,
                error="Missing required parameters for reading email"
            )

        try:
            # Connect to IMAP server
            mail = imaplib.IMAP4_SSL(imap_server, imap_port)
            mail.login(username, password)
            mail.select(folder)

            # Fetch email
            status, data = mail.fetch(email_id, '(RFC822)')
            if status != 'OK':
                return ToolResult(
                    success=False,
                    error=f"Failed to fetch email {email_id}"
                )

            # Parse email
            raw_email = data[0][1]
            msg = email.message_from_bytes(raw_email)

            # Extract headers
            subject = self._decode_header(msg['Subject'])
            from_addr = msg['From']
            date = msg['Date']

            # Extract body
            body_text = ""
            if msg.is_multipart():
                for part in msg.walk():
                    if part.get_content_type() == "text/plain":
                        body_text = part.get_payload(decode=True).decode()
                        break
            else:
                body_text = msg.get_payload(decode=True).decode()

            mail.close()
            mail.logout()

            return ToolResult(
                success=True,
                data={
                    "message": f"Email {email_id} retrieved successfully",
                    "email_id": email_id,
                    "from": from_addr,
                    "subject": subject,
                    "date": date,
                    "body": body_text[:1000] + ("..." if len(body_text) > 1000 else ""),
                    "body_length": len(body_text)
                }
            )

        except imaplib.IMAP4.error as e:
            logger.error(f"IMAP error: {e}")
            return ToolResult(
                success=False,
                error=f"IMAP error: {str(e)}"
            )
        except Exception as e:
            logger.error(f"Failed to read email: {e}", exc_info=True)
            return ToolResult(
                success=False,
                error=f"Failed to read email: {str(e)}"
            )

    def _list_emails(
        self,
        imap_server: str | None,
        imap_port: int,
        username: str | None,
        password: str | None,
        folder: str,
        max_emails: int,
        unread_only: bool
    ) -> ToolResult:
        """List emails from mailbox."""
        if not all([imap_server, username, password]):
            return ToolResult(
                success=False,
                error="Missing required parameters for listing emails"
            )

        try:
            # Connect to IMAP server
            mail = imaplib.IMAP4_SSL(imap_server, imap_port)
            mail.login(username, password)
            mail.select(folder)

            # Search for emails
            search_criteria = 'UNSEEN' if unread_only else 'ALL'
            status, messages = mail.search(None, search_criteria)

            if status != 'OK':
                return ToolResult(
                    success=False,
                    error="Failed to search emails"
                )

            email_ids = messages[0].split()
            email_ids = email_ids[-max_emails:]  # Get last N emails

            # Fetch email headers
            email_list = []
            for email_id in email_ids:
                status, data = mail.fetch(email_id, '(BODY[HEADER.FIELDS (FROM SUBJECT DATE)])')
                if status == 'OK':
                    msg = email.message_from_bytes(data[0][1])
                    email_list.append({
                        "id": email_id.decode(),
                        "from": msg['From'],
                        "subject": self._decode_header(msg['Subject']),
                        "date": msg['Date']
                    })

            mail.close()
            mail.logout()

            return ToolResult(
                success=True,
                data={
                    "message": f"Retrieved {len(email_list)} email(s)",
                    "count": len(email_list),
                    "emails": email_list,
                    "folder": folder,
                    "unread_only": unread_only
                }
            )

        except imaplib.IMAP4.error as e:
            logger.error(f"IMAP error: {e}")
            return ToolResult(
                success=False,
                error=f"IMAP error: {str(e)}"
            )
        except Exception as e:
            logger.error(f"Failed to list emails: {e}", exc_info=True)
            return ToolResult(
                success=False,
                error=f"Failed to list emails: {str(e)}"
            )

    @staticmethod
    def _decode_header(header: str) -> str:
        """Decode email header."""
        if header is None:
            return ""
        decoded = decode_header(header)
        return ''.join([
            text.decode(encoding or 'utf-8') if isinstance(text, bytes) else text
            for text, encoding in decoded
        ])
