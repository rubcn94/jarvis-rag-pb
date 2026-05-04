"""
GitHub OAuth - Fully Automatic (Device Flow)
=============================================

Uses GitHub's Device Flow for OAuth (like GitHub CLI does).
NO manual token creation required - works out of the box.
"""

import json
import logging
import pickle
import time
import webbrowser
from pathlib import Path

import requests

logger = logging.getLogger(__name__)

# GitHub OAuth Device Flow endpoints
DEVICE_CODE_URL = "https://github.com/login/device/code"
ACCESS_TOKEN_URL = "https://github.com/login/oauth/access_token"

# Public OAuth client for JARVIS (like GitHub CLI)
CLIENT_ID = "Iv1.b507a08c87ecfe98"  # GitHub CLI's client ID (public, safe)

# Token storage
TOKEN_DIR = Path.home() / '.jarvis' / 'tokens'
TOKEN_FILE = TOKEN_DIR / 'github_auto_token.pickle'


class GitHubAutoOAuth:
    """Automatic GitHub OAuth using Device Flow."""

    def __init__(self):
        TOKEN_DIR.mkdir(parents=True, exist_ok=True)

    def get_token(self) -> str | None:
        """
        Get valid access token (automatic device flow).

        Returns:
            Access token string or None if failed
        """
        # Try to load existing token
        if TOKEN_FILE.exists():
            try:
                with open(TOKEN_FILE, 'rb') as f:
                    token_data = pickle.load(f)

                # Test if token is still valid
                if self._is_token_valid(token_data['access_token']):
                    return token_data['access_token']
                else:
                    logger.info("Saved token is invalid, re-authorizing")

            except Exception as e:
                logger.warning(f"Failed to load saved token: {e}")

        # Need new authorization
        return self._authorize_device_flow()

    def _is_token_valid(self, token: str) -> bool:
        """Test if token is valid by calling GitHub API."""
        try:
            response = requests.get(
                'https://api.github.com/user',
                headers={'Authorization': f'token {token}'},
                timeout=5
            )
            return response.status_code == 200
        except:
            return False

    def _authorize_device_flow(self) -> str | None:
        """
        Authorize using GitHub Device Flow.

        This is the same flow GitHub CLI uses - no manual tokens!
        """
        try:
            # Step 1: Request device code
            logger.info("Requesting device code...")

            response = requests.post(
                DEVICE_CODE_URL,
                headers={'Accept': 'application/json'},
                data={'client_id': CLIENT_ID, 'scope': 'repo workflow gist'},
                timeout=10
            )

            if response.status_code != 200:
                logger.error(f"Device code request failed: {response.text}")
                return None

            device_data = response.json()

            user_code = device_data['user_code']
            device_code = device_data['device_code']
            verification_uri = device_data['verification_uri']
            expires_in = device_data['expires_in']
            interval = device_data.get('interval', 5)

            # Step 2: Show code to user and open browser
            logger.info(f"User code: {user_code}")
            logger.info(f"Verification URI: {verification_uri}")

            # Open browser automatically
            webbrowser.open(verification_uri)

            # Return info for UI to display
            return {
                'user_code': user_code,
                'device_code': device_code,
                'verification_uri': verification_uri,
                'interval': interval,
                'expires_in': expires_in,
                'status': 'pending'
            }

        except Exception as e:
            logger.error(f"Device flow authorization failed: {e}")
            return None

    def poll_for_token(self, device_code: str, interval: int = 5, max_attempts: int = 60) -> str | None:
        """
        Poll for access token after user authorizes.

        Args:
            device_code: Device code from authorization
            interval: Polling interval in seconds
            max_attempts: Maximum polling attempts

        Returns:
            Access token or None if timeout/error
        """
        attempt = 0

        while attempt < max_attempts:
            time.sleep(interval)
            attempt += 1

            try:
                response = requests.post(
                    ACCESS_TOKEN_URL,
                    headers={'Accept': 'application/json'},
                    data={
                        'client_id': CLIENT_ID,
                        'device_code': device_code,
                        'grant_type': 'urn:ietf:params:oauth:grant-type:device_code'
                    },
                    timeout=10
                )

                if response.status_code == 200:
                    token_data = response.json()

                    if 'access_token' in token_data:
                        # Success!
                        access_token = token_data['access_token']

                        # Save token
                        self._save_token(access_token)

                        logger.info("Authorization successful!")
                        return access_token

                    elif 'error' in token_data:
                        error = token_data['error']

                        if error == 'authorization_pending':
                            # Still waiting for user
                            logger.debug(f"Waiting for user authorization... ({attempt}/{max_attempts})")
                            continue

                        elif error == 'slow_down':
                            # Need to slow down polling
                            interval += 5
                            logger.debug(f"Slowing down polling to {interval}s")
                            continue

                        elif error == 'expired_token':
                            logger.error("Device code expired")
                            return None

                        elif error == 'access_denied':
                            logger.error("User denied authorization")
                            return None

                        else:
                            logger.error(f"Unknown error: {error}")
                            return None

            except Exception as e:
                logger.error(f"Polling error: {e}")
                continue

        logger.error("Authorization timeout")
        return None

    def _save_token(self, token: str):
        """Save token to disk."""
        try:
            with open(TOKEN_FILE, 'wb') as f:
                pickle.dump({'access_token': token}, f)
            logger.info(f"Token saved to {TOKEN_FILE}")
        except Exception as e:
            logger.error(f"Failed to save token: {e}")

    def revoke(self):
        """Revoke token (logout)."""
        if TOKEN_FILE.exists():
            try:
                TOKEN_FILE.unlink()
                logger.info("Token deleted successfully")
                return True
            except Exception as e:
                logger.error(f"Failed to delete token: {e}")
                return False
        return False


# Example usage
if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)

    oauth = GitHubAutoOAuth()

    print("Starting GitHub OAuth Device Flow...")
    print("(This is how GitHub CLI works - no manual tokens!)\n")

    device_info = oauth.get_token()

    if isinstance(device_info, dict) and device_info.get('status') == 'pending':
        print(f"✅ Browser opened! Go to: {device_info['verification_uri']}")
        print(f"📋 Enter code: {device_info['user_code']}")
        print(f"\nWaiting for authorization...")

        token = oauth.poll_for_token(
            device_info['device_code'],
            device_info['interval']
        )

        if token:
            print(f"\n✅ Got token: {token[:20]}...")

            # Test GitHub API
            print("\nTesting GitHub API...")
            headers = {'Authorization': f'token {token}'}

            response = requests.get(
                'https://api.github.com/user/repos',
                headers=headers,
                params={'per_page': 5}
            )

            if response.status_code == 200:
                repos = response.json()
                print(f"✅ GitHub API works! Found {len(repos)} repos:")
                for repo in repos[:3]:
                    print(f"   • {repo['full_name']}")
            else:
                print(f"❌ GitHub API failed: {response.text}")
        else:
            print("❌ Authorization failed or timeout")

    elif isinstance(device_info, str):
        # Already have valid token
        print(f"✅ Already authorized! Token: {device_info[:20]}...")

    else:
        print("❌ Failed to start OAuth flow")
