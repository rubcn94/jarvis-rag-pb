"""Gmail Cleaner Tool - Multi-account email cleaning for JARVIS."""

import logging
import pickle
from datetime import datetime, timedelta
from pathlib import Path

from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from ...security.security_manager import Permission
from ..base_tool import BaseTool
from ..tool_registry import ParameterType, ToolParameter, ToolResult

logger = logging.getLogger(__name__)

# Constants
SCOPES = ['https://mail.google.com/']
BASE_DIR = Path(__file__).parent.parent.parent.parent
GMAIL_CREDENTIALS_DIR = BASE_DIR / 'gmail_credentials'
GMAIL_TOKENS_DIR = BASE_DIR / 'gmail_tokens'

# Ensure directories exist
GMAIL_CREDENTIALS_DIR.mkdir(exist_ok=True)
GMAIL_TOKENS_DIR.mkdir(exist_ok=True)


class GmailCleanerTool(BaseTool):
    """Gmail multi-account cleaner with spam, trash, and smart filters."""

    @property
    def name(self) -> str:
        return "gmail_cleaner"

    @property
    def description(self) -> str:
        return "Clean spam, trash, and unwanted emails from multiple Gmail accounts"

    @property
    def category(self) -> str:
        return "productivity"

    @property
    def required_permission(self) -> Permission:
        return Permission.WRITE  # Deleting emails requires write permission

    def parameters(self) -> list[ToolParameter]:
        """Define tool parameters."""
        return [
            ToolParameter(
                name="operation",
                type=ParameterType.STRING,
                description="Operation: 'quick_clean' (spam+trash), 'full_clean' (all settings), 'clean_account' (single account)",
                required=True
            ),
            ToolParameter(
                name="email",
                type=ParameterType.STRING,
                description="Gmail account email (required for 'clean_account' operation)",
                required=False
            ),
            ToolParameter(
                name="clean_spam",
                type=ParameterType.BOOLEAN,
                description="Clean spam folder",
                required=False
            ),
            ToolParameter(
                name="clean_trash",
                type=ParameterType.BOOLEAN,
                description="Clean trash folder",
                required=False
            ),
            ToolParameter(
                name="delete_promotions",
                type=ParameterType.BOOLEAN,
                description="Delete promotional emails",
                required=False
            ),
            ToolParameter(
                name="days_old",
                type=ParameterType.INTEGER,
                description="Only delete emails older than X days (0 = delete all)",
                required=False
            ),
            ToolParameter(
                name="custom_query",
                type=ParameterType.STRING,
                description="Custom Gmail search query (e.g., 'from:sender@example.com subject:newsletter')",
                required=False
            )
        ]

    def _get_gmail_service(self, email: str):
        """Authenticate and return Gmail service."""
        token_file = GMAIL_TOKENS_DIR / f"{email}.pickle"
        creds_file = GMAIL_CREDENTIALS_DIR / f"{email}.json"

        creds = None

        # Load existing token
        if token_file.exists():
            with open(token_file, 'rb') as f:
                creds = pickle.load(f)

        # Refresh or authenticate
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                try:
                    creds.refresh(Request())
                except Exception as e:
                    logger.warning(f"Error refreshing token: {e}")
                    creds = None

            if not creds:
                if not creds_file.exists():
                    raise FileNotFoundError(
                        f"Credentials file not found: {creds_file}\n"
                        "Please download from Google Cloud Console"
                    )

                flow = InstalledAppFlow.from_client_secrets_file(
                    str(creds_file), SCOPES
                )
                creds = flow.run_local_server(port=0)

            # Save token
            with open(token_file, 'wb') as f:
                pickle.dump(creds, f)

        return build('gmail', 'v1', credentials=creds)

    def _count_messages(self, service, query: str, days_old: int = 0) -> int:
        """Count messages matching query (without deleting)."""
        try:
            date_limit = (datetime.now() - timedelta(days=days_old)).strftime('%Y/%m/%d')
            full_query = f"{query} before:{date_limit}" if days_old > 0 else query

            logger.info(f"Testing query: {full_query}")

            results = service.users().messages().list(
                userId='me',
                q=full_query,
                maxResults=500
            ).execute()

            messages = results.get('messages', [])
            return len(messages)

        except Exception as e:
            logger.error(f"Error counting messages: {e}")
            return 0

    def _delete_messages(self, service, query: str, days_old: int = 0) -> int:
        """Delete messages matching query older than days_old."""
        try:
            date_limit = (datetime.now() - timedelta(days=days_old)).strftime('%Y/%m/%d')
            full_query = f"{query} before:{date_limit}" if days_old > 0 else query

            logger.info(f"Delete query: {full_query}")

            results = service.users().messages().list(
                userId='me',
                q=full_query,
                maxResults=500
            ).execute()

            messages = results.get('messages', [])

            if not messages:
                return 0

            count = 0
            for msg in messages:
                service.users().messages().delete(userId='me', id=msg['id']).execute()
                count += 1

            return count

        except Exception as e:
            logger.error(f"Error deleting messages: {e}")
            return 0

    def _cleanup_account(self, email: str, settings: dict) -> dict:
        """Clean up a single Gmail account."""
        try:
            service = self._get_gmail_service(email)

            # Get account info
            profile = service.users().getProfile(userId='me').execute()
            actual_email = profile.get('emailAddress')

            stats = {
                'email': actual_email,
                'spam': 0,
                'trash': 0,
                'promotions': 0,
                'custom': 0
            }

            # Clean spam
            if settings.get('clean_spam', True):
                stats['spam'] = self._delete_messages(
                    service,
                    'in:spam',
                    settings.get('days_old', 0)
                )

            # Clean trash
            if settings.get('clean_trash', True):
                stats['trash'] = self._delete_messages(
                    service,
                    'in:trash',
                    settings.get('days_old', 0)
                )

            # Delete promotions
            if settings.get('delete_promotions', False):
                stats['promotions'] = self._delete_messages(
                    service,
                    'category:promotions',
                    settings.get('days_old', 60)
                )

            # Custom query
            custom_query = settings.get('custom_query', '').strip()
            if custom_query:
                stats['custom'] = self._delete_messages(
                    service,
                    custom_query,
                    settings.get('days_old', 0)
                )

            stats['total'] = stats['spam'] + stats['trash'] + stats['promotions'] + stats['custom']
            return stats

        except Exception as e:
            logger.error(f"Error processing {email}: {e}")
            return {'error': str(e), 'email': email}

    def _get_configured_accounts(self) -> list[str]:
        """Get list of configured Gmail accounts."""
        accounts = []
        for creds_file in GMAIL_CREDENTIALS_DIR.glob("*.json"):
            if creds_file.stem != "credentials.example":
                accounts.append(creds_file.stem)
        return accounts

    def execute(self, **params) -> ToolResult:
        """Execute Gmail cleaning operation."""
        operation = params.get("operation", "quick_clean")

        try:
            if operation == "quick_clean":
                # Quick clean: spam + trash from all accounts
                settings = {
                    'clean_spam': True,
                    'clean_trash': True,
                    'delete_promotions': False,
                    'days_old': 0
                }

                accounts = self._get_configured_accounts()
                if not accounts:
                    return ToolResult(
                        success=False,
                        error="No Gmail accounts configured. Add credentials to gmail_credentials/ folder."
                    )

                results = []
                for email in accounts:
                    stats = self._cleanup_account(email, settings)
                    results.append(stats)

                total_deleted = sum(r.get('total', 0) for r in results if 'total' in r)
                return ToolResult(
                    success=True,
                    data=f"✅ Quick clean completed!\n"
                         f"Accounts: {len(results)}\n"
                         f"Total deleted: {total_deleted} emails\n"
                         f"Details: {results}"
                )

            elif operation == "clean_account":
                # Clean specific account
                email = params.get("email")
                if not email:
                    return ToolResult(
                        success=False,
                        error="Error: 'email' parameter required for clean_account operation"
                    )

                settings = {
                    'clean_spam': params.get('clean_spam', True),
                    'clean_trash': params.get('clean_trash', True),
                    'delete_promotions': params.get('delete_promotions', False),
                    'days_old': params.get('days_old', 0),
                    'custom_query': params.get('custom_query', '')
                }

                stats = self._cleanup_account(email, settings)

                if 'error' in stats:
                    return ToolResult(
                        success=False,
                        error=f"Error cleaning {email}: {stats['error']}"
                    )

                result_msg = (
                    f"✅ Account cleaned: {stats['email']}\n"
                    f"Spam: {stats['spam']}\n"
                    f"Trash: {stats['trash']}\n"
                    f"Promotions: {stats['promotions']}\n"
                )
                if stats.get('custom', 0) > 0:
                    result_msg += f"Custom filters: {stats['custom']}\n"
                result_msg += f"Total: {stats['total']}"

                return ToolResult(success=True, data=result_msg)

            elif operation == "full_clean":
                # Full clean with all settings
                settings = {
                    'clean_spam': params.get('clean_spam', True),
                    'clean_trash': params.get('clean_trash', True),
                    'delete_promotions': params.get('delete_promotions', False),
                    'days_old': params.get('days_old', 0),
                    'custom_query': params.get('custom_query', '')
                }

                accounts = self._get_configured_accounts()
                if not accounts:
                    return ToolResult(
                        success=False,
                        error="No Gmail accounts configured."
                    )

                results = []
                for email in accounts:
                    stats = self._cleanup_account(email, settings)
                    results.append(stats)

                total_deleted = sum(r.get('total', 0) for r in results if 'total' in r)
                return ToolResult(
                    success=True,
                    data=f"✅ Full clean completed!\n"
                         f"Accounts: {len(results)}\n"
                         f"Total deleted: {total_deleted} emails\n"
                         f"Details: {results}"
                )

            elif operation == "test_filter":
                # Test custom filter (count only, no delete)
                email = params.get("email")
                if not email:
                    return ToolResult(
                        success=False,
                        error="Error: 'email' parameter required for test_filter operation"
                    )

                custom_query = params.get('custom_query', '').strip()
                if not custom_query:
                    return ToolResult(
                        success=False,
                        error="No custom query provided. Add filters first."
                    )

                try:
                    service = self._get_gmail_service(email)
                    count = self._count_messages(service, custom_query, params.get('days_old', 0))

                    return ToolResult(
                        success=True,
                        data=f"🔍 Test Filter Results for {email}:\n"
                             f"Query: {custom_query}\n"
                             f"Found: {count} emails matching this filter\n\n"
                             f"(No emails deleted - this is a test)"
                    )

                except Exception as e:
                    return ToolResult(
                        success=False,
                        error=f"Test failed: {str(e)}"
                    )

            else:
                return ToolResult(
                    success=False,
                    error=f"Unknown operation: {operation}\n"
                          "Valid operations: quick_clean, clean_account, full_clean, test_filter"
                )

        except Exception as e:
            logger.error(f"Gmail cleaner error: {e}", exc_info=True)
            return ToolResult(
                success=False,
                error=f"Error: {str(e)}"
            )
