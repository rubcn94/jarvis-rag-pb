"""
OAuth 2.0 Setup Assistant for JARVIS
=====================================

This script helps you set up OAuth 2.0 authentication for:
- Gmail (read/send emails)
- Google Drive (ingest documents for RAG)
- GitHub (repository operations)

Run this ONCE to configure OAuth, then JARVIS will handle authorization automatically.
"""

import json
import os
import sys
from pathlib import Path

def print_header(text):
    """Print section header."""
    print(f"\n{'=' * 60}")
    print(f"  {text}")
    print('=' * 60)

def print_step(number, text):
    """Print step instruction."""
    print(f"\n[{number}] {text}")

def wait_for_enter():
    """Wait for user to press Enter."""
    input("\n  Press Enter to continue...")

def create_google_credentials():
    """Guide user through Google OAuth setup."""
    print_header("Google OAuth Setup (Gmail + Drive)")

    print("""
JARVIS needs OAuth credentials to access your Gmail and Google Drive.
This is a ONE-TIME setup. After this, JARVIS will handle authorization automatically.

IMPORTANT: You need a Google Cloud project with OAuth credentials.
If you don't have one, follow these steps:
""")

    print_step(1, "Go to Google Cloud Console:")
    print("   https://console.cloud.google.com/")

    print_step(2, "Create a new project:")
    print("   - Click 'Select Project' → 'New Project'")
    print("   - Name: 'JARVIS OAuth'")
    print("   - Click 'Create'")

    wait_for_enter()

    print_step(3, "Enable Gmail API:")
    print("   https://console.cloud.google.com/apis/library/gmail.googleapis.com")
    print("   Click 'Enable'")

    print_step(4, "Enable Google Drive API:")
    print("   https://console.cloud.google.com/apis/library/drive.googleapis.com")
    print("   Click 'Enable'")

    wait_for_enter()

    print_step(5, "Configure OAuth Consent Screen:")
    print("   https://console.cloud.google.com/apis/credentials/consent")
    print("   - User Type: External → Create")
    print("   - App name: 'JARVIS'")
    print("   - User support email: your email")
    print("   - Developer email: your email")
    print("   - Save and Continue (skip scopes)")
    print("   - Add yourself as test user → Save")

    wait_for_enter()

    print_step(6, "Create OAuth Client ID:")
    print("   https://console.cloud.google.com/apis/credentials")
    print("   - Create Credentials → OAuth client ID")
    print("   - Application type: Desktop app")
    print("   - Name: 'JARVIS Desktop'")
    print("   - Create")

    print_step(7, "Download credentials:")
    print("   - Click Download JSON button")
    print("   - Save the file")

    wait_for_enter()

    # Ask for credentials file path
    while True:
        print("\nPaste the full path to your downloaded credentials JSON file:")
        creds_path = input("Path: ").strip().strip('"')

        if not creds_path:
            print("❌ Path cannot be empty")
            continue

        creds_path = Path(creds_path)
        if not creds_path.exists():
            print(f"❌ File not found: {creds_path}")
            continue

        # Validate JSON
        try:
            with open(creds_path, 'r') as f:
                creds_data = json.load(f)
            if 'installed' not in creds_data and 'web' not in creds_data:
                print("❌ Invalid credentials file format")
                continue
        except json.JSONDecodeError:
            print("❌ Invalid JSON file")
            continue

        # Copy to config directory
        config_dir = Path(__file__).parent / 'config'
        config_dir.mkdir(exist_ok=True)

        # Save as both gmail and gdrive credentials (same OAuth app)
        gmail_creds = config_dir / 'gmail_credentials.json'
        gdrive_creds = config_dir / 'gdrive_credentials.json'

        with open(creds_path, 'r') as src:
            content = src.read()
            with open(gmail_creds, 'w') as dst:
                dst.write(content)
            with open(gdrive_creds, 'w') as dst:
                dst.write(content)

        print(f"\n✅ Google credentials saved:")
        print(f"   - {gmail_creds}")
        print(f"   - {gdrive_creds}")
        break

def create_github_token():
    """Guide user through GitHub token setup."""
    print_header("GitHub Personal Access Token Setup")

    print("""
JARVIS needs a GitHub Personal Access Token (PAT) to access repositories.
This is simpler than OAuth and works just as well.
""")

    print_step(1, "Go to GitHub Token Settings:")
    print("   https://github.com/settings/tokens/new")

    print_step(2, "Configure token:")
    print("   - Note: 'JARVIS GitHub Access'")
    print("   - Expiration: No expiration (or 1 year)")
    print("   - Select scopes:")
    print("     ✅ repo (Full control of private repositories)")
    print("     ✅ workflow (Update GitHub Action workflows)")
    print("     ✅ gist (Create gists)")

    print_step(3, "Generate token:")
    print("   - Scroll down → 'Generate token'")
    print("   - COPY THE TOKEN (you'll only see it once!)")

    wait_for_enter()

    # Ask for token
    while True:
        print("\nPaste your GitHub Personal Access Token:")
        token = input("Token (starts with 'ghp_'): ").strip()

        if not token:
            print("❌ Token cannot be empty")
            continue

        if not token.startswith('ghp_') and not token.startswith('github_pat_'):
            print("❌ Invalid token format (should start with 'ghp_' or 'github_pat_')")
            continue

        # Save to environment file
        env_file = Path.home() / '.jarvis' / '.env'
        env_file.parent.mkdir(parents=True, exist_ok=True)

        # Read existing env vars
        env_vars = {}
        if env_file.exists():
            with open(env_file, 'r') as f:
                for line in f:
                    if '=' in line and not line.startswith('#'):
                        key, val = line.strip().split('=', 1)
                        env_vars[key] = val

        # Update GitHub token
        env_vars['GITHUB_TOKEN'] = token

        # Write back
        with open(env_file, 'w') as f:
            f.write("# JARVIS Environment Variables\n")
            f.write("# Generated by setup_oauth.py\n\n")
            for key, val in env_vars.items():
                f.write(f"{key}={val}\n")

        print(f"\n✅ GitHub token saved to: {env_file}")
        print("   JARVIS will load it automatically")
        break

def main():
    """Main setup flow."""
    print("""
╔════════════════════════════════════════════════════════════╗
║                                                            ║
║           JARVIS OAuth 2.0 Setup Assistant                ║
║                                                            ║
║  This will set up authentication for:                     ║
║    • Gmail (read/send emails)                             ║
║    • Google Drive (ingest documents)                      ║
║    • GitHub (repository operations)                       ║
║                                                            ║
╚════════════════════════════════════════════════════════════╝
""")

    # Ask what to configure
    while True:
        print("\nWhat would you like to configure?")
        print("  [1] Google (Gmail + Drive)")
        print("  [2] GitHub")
        print("  [3] Both")
        print("  [4] Exit")

        choice = input("\nChoice (1-4): ").strip()

        if choice == '1':
            create_google_credentials()
            print("\n✅ Google OAuth setup complete!")
            print("\nNext time you use Gmail or Drive in JARVIS,")
            print("a browser window will open for authorization.")
            print("Authorize once, and JARVIS will remember it.")
            break
        elif choice == '2':
            create_github_token()
            print("\n✅ GitHub setup complete!")
            break
        elif choice == '3':
            create_google_credentials()
            create_github_token()
            print("\n✅ All OAuth setups complete!")
            break
        elif choice == '4':
            print("\nSetup cancelled.")
            sys.exit(0)
        else:
            print("❌ Invalid choice. Please enter 1, 2, 3, or 4.")

    print("\n" + "=" * 60)
    print("  Setup Complete! 🎉")
    print("=" * 60)
    print("\nYou can now use JARVIS with:")
    print("  • gmail_oauth tool (for Gmail)")
    print("  • gdrive_oauth tool (for Google Drive)")
    print("  • github_oauth tool (for GitHub)")
    print("\nRun JARVIS and try it out!")

if __name__ == '__main__':
    main()
