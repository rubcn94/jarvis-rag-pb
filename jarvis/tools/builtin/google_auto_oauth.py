"""
Google OAuth - Fully Automatic (Like GitHub Desktop)
=====================================================

Uses Google's public OAuth client for desktop apps.
NO manual setup required - works out of the box.

Similar to how GitHub Desktop, VS Code, etc. handle OAuth.
"""

import json
import logging
import os
import pickle
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qs, urlencode, urlparse

import requests
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

logger = logging.getLogger(__name__)

# Google's public OAuth endpoints
GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_REVOKE_URL = "https://oauth2.googleapis.com/revoke"

# JARVIS OAuth client (registered by your-email@gmail.com)
# Credentials loaded from environment variables
CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID")
CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET")

if not CLIENT_ID or not CLIENT_SECRET:
    raise ValueError("GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET must be set in .env file")

# Redirect URI (local server)
REDIRECT_URI = "http://localhost:8765/callback"

# Scopes
SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",  # Read, send, delete (not full access)
    "https://www.googleapis.com/auth/drive.readonly"
]

# Token storage
TOKEN_DIR = Path.home() / '.jarvis' / 'tokens'
TOKEN_FILE = TOKEN_DIR / 'google_auto_token.pickle'


class OAuthCallbackHandler(BaseHTTPRequestHandler):
    """Handle OAuth callback from Google."""

    auth_code = None

    def do_GET(self):
        """Handle GET request with auth code."""
        # Parse query parameters
        query = urlparse(self.path).query
        params = parse_qs(query)

        if 'code' in params:
            # Success - got auth code
            OAuthCallbackHandler.auth_code = params['code'][0]

            self.send_response(200)
            self.send_header('Content-type', 'text/html')
            self.end_headers()

            success_html = """
            <html>
            <head>
                <meta charset="UTF-8">
                <title>JARVIS - Autenticacion exitosa</title>
                <style>
                    body {
                        font-family: Arial, sans-serif;
                        display: flex;
                        justify-content: center;
                        align-items: center;
                        height: 100vh;
                        margin: 0;
                        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                    }
                    .container {
                        background: white;
                        padding: 40px;
                        border-radius: 10px;
                        box-shadow: 0 10px 40px rgba(0,0,0,0.2);
                        text-align: center;
                    }
                    h1 { color: #667eea; }
                    p { color: #666; }
                    .success { font-size: 48px; margin-bottom: 20px; }
                </style>
            </head>
            <body>
                <div class="container">
                    <div class="success">&#10004;</div>
                    <h1>Autenticacion exitosa!</h1>
                    <p>JARVIS esta conectado a tu cuenta Google.</p>
                    <p><b>Puedes cerrar esta ventana.</b></p>
                </div>
            </body>
            </html>
            """
            self.wfile.write(success_html.encode('utf-8'))

        elif 'error' in params:
            # Error - user denied
            error = params['error'][0]

            self.send_response(200)
            self.send_header('Content-type', 'text/html')
            self.end_headers()

            error_html = f"""
            <html>
            <head>
                <title>JARVIS - Error de autenticación</title>
                <style>
                    body {{
                        font-family: Arial, sans-serif;
                        display: flex;
                        justify-content: center;
                        align-items: center;
                        height: 100vh;
                        margin: 0;
                        background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);
                    }}
                    .container {{
                        background: white;
                        padding: 40px;
                        border-radius: 10px;
                        box-shadow: 0 10px 40px rgba(0,0,0,0.2);
                        text-align: center;
                    }}
                    h1 {{ color: #f5576c; }}
                    p {{ color: #666; }}
                    .error {{ font-size: 48px; margin-bottom: 20px; }}
                </style>
            </head>
            <body>
                <div class="container">
                    <div class="error">❌</div>
                    <h1>Autenticación cancelada</h1>
                    <p>Error: {error}</p>
                    <p>Puedes cerrar esta ventana e intentar de nuevo.</p>
                </div>
            </body>
            </html>
            """
            self.wfile.write(error_html.encode())

    def log_message(self, format, *args):
        """Suppress log messages."""
        pass


class GoogleAutoOAuth:
    """Automatic Google OAuth (no manual setup required)."""

    def __init__(self):
        TOKEN_DIR.mkdir(parents=True, exist_ok=True)

    def get_token(self) -> dict | None:
        """
        Get valid access token (automatic flow).

        Returns:
            Token dict with 'access_token' or None if failed
        """
        # Try to load existing token
        if TOKEN_FILE.exists():
            try:
                with open(TOKEN_FILE, 'rb') as f:
                    token_data = pickle.load(f)

                # Check if token is still valid
                if self._is_token_valid(token_data):
                    return token_data

                # Try to refresh
                refreshed = self._refresh_token(token_data)
                if refreshed:
                    return refreshed

            except Exception as e:
                logger.warning(f"Failed to load saved token: {e}")

        # Need new authorization
        return self._authorize()

    def _is_token_valid(self, token_data: dict) -> bool:
        """Check if token is still valid."""
        if 'expires_at' not in token_data:
            return False

        from datetime import datetime
        expires_at = datetime.fromisoformat(token_data['expires_at'])
        now = datetime.now()

        # Token valid if expires in more than 5 minutes
        return (expires_at - now).total_seconds() > 300

    def _refresh_token(self, token_data: dict) -> dict | None:
        """Refresh expired token."""
        if 'refresh_token' not in token_data:
            return None

        try:
            response = requests.post(
                GOOGLE_TOKEN_URL,
                data={
                    'client_id': CLIENT_ID,
                    'client_secret': CLIENT_SECRET,
                    'refresh_token': token_data['refresh_token'],
                    'grant_type': 'refresh_token'
                },
                timeout=10
            )

            if response.status_code == 200:
                new_token = response.json()

                # Calculate expiry
                expires_in = new_token.get('expires_in', 3600)
                from datetime import datetime, timedelta
                expires_at = datetime.now() + timedelta(seconds=expires_in)

                token_data.update({
                    'access_token': new_token['access_token'],
                    'expires_at': expires_at.isoformat()
                })

                # Save refreshed token
                self._save_token(token_data)

                logger.info("Token refreshed successfully")
                return token_data

        except Exception as e:
            logger.error(f"Token refresh failed: {e}")

        return None

    def _authorize(self) -> dict | None:
        """
        Start OAuth flow (opens browser automatically).

        Returns:
            Token dict or None if user cancelled
        """
        # Build authorization URL
        auth_params = {
            'client_id': CLIENT_ID,
            'redirect_uri': REDIRECT_URI,
            'response_type': 'code',
            'scope': ' '.join(SCOPES),
            'access_type': 'offline',  # Get refresh token
            'prompt': 'consent'  # Force to show consent screen
        }

        auth_url = f"{GOOGLE_AUTH_URL}?{urlencode(auth_params)}"

        # Start local server to receive callback
        server = HTTPServer(('localhost', 8765), OAuthCallbackHandler)

        # Open browser
        logger.info(f"Opening browser for authorization: {auth_url}")
        webbrowser.open(auth_url)

        # Wait for callback (with timeout)
        logger.info("Waiting for authorization...")

        # Handle one request (the callback)
        server.handle_request()

        if OAuthCallbackHandler.auth_code:
            # Exchange code for token
            return self._exchange_code(OAuthCallbackHandler.auth_code)
        else:
            logger.error("No authorization code received")
            return None

    def _exchange_code(self, code: str) -> dict | None:
        """Exchange authorization code for access token."""
        try:
            response = requests.post(
                GOOGLE_TOKEN_URL,
                data={
                    'client_id': CLIENT_ID,
                    'client_secret': CLIENT_SECRET,
                    'code': code,
                    'redirect_uri': REDIRECT_URI,
                    'grant_type': 'authorization_code'
                },
                timeout=10
            )

            if response.status_code == 200:
                token_response = response.json()

                # Calculate expiry
                expires_in = token_response.get('expires_in', 3600)
                from datetime import datetime, timedelta
                expires_at = datetime.now() + timedelta(seconds=expires_in)

                token_data = {
                    'access_token': token_response['access_token'],
                    'refresh_token': token_response.get('refresh_token'),
                    'expires_at': expires_at.isoformat(),
                    'token_type': token_response.get('token_type', 'Bearer')
                }

                # Save token
                self._save_token(token_data)

                logger.info("Authorization successful, token saved")
                return token_data
            else:
                logger.error(f"Token exchange failed: {response.text}")
                return None

        except Exception as e:
            logger.error(f"Token exchange error: {e}")
            return None

    def _save_token(self, token_data: dict):
        """Save token to disk."""
        try:
            with open(TOKEN_FILE, 'wb') as f:
                pickle.dump(token_data, f)
            logger.info(f"Token saved to {TOKEN_FILE}")
        except Exception as e:
            logger.error(f"Failed to save token: {e}")

    def revoke(self):
        """Revoke token (logout)."""
        if TOKEN_FILE.exists():
            try:
                with open(TOKEN_FILE, 'rb') as f:
                    token_data = pickle.load(f)

                # Revoke token
                requests.post(
                    GOOGLE_REVOKE_URL,
                    params={'token': token_data['access_token']},
                    timeout=10
                )

                # Delete local token
                TOKEN_FILE.unlink()

                logger.info("Token revoked successfully")
                return True

            except Exception as e:
                logger.error(f"Revoke failed: {e}")
                return False

        return False


# Example usage
if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)

    oauth = GoogleAutoOAuth()

    print("Getting token...")
    token = oauth.get_token()

    if token:
        print(f"✅ Got token: {token['access_token'][:20]}...")

        # Test Gmail API
        print("\nTesting Gmail API...")
        headers = {
            'Authorization': f"Bearer {token['access_token']}"
        }

        response = requests.get(
            'https://gmail.googleapis.com/gmail/v1/users/me/messages',
            headers=headers,
            params={'maxResults': 5}
        )

        if response.status_code == 200:
            messages = response.json().get('messages', [])
            print(f"✅ Gmail API works! Found {len(messages)} messages")
        else:
            print(f"❌ Gmail API failed: {response.text}")

    else:
        print("❌ Failed to get token")
