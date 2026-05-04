# OAuth Configuration Directory

⚠️ **This directory contains sensitive OAuth credentials - NEVER commit actual files to Git!**

## Directory Structure

```
config/oauth/
├── README.md                    # This file (safe to commit)
├── client_secret_*.json         # ❌ Google OAuth client secret (NEVER commit)
├── gdrive_credentials/          # ❌ Google Drive credentials (NEVER commit)
│   └── README.md                # ✅ Instructions (safe to commit)
├── gdrive_tokens/               # ❌ Google Drive tokens (NEVER commit)
├── gmail_credentials/           # ❌ Gmail credentials (NEVER commit)
│   └── README.md                # ✅ Instructions (safe to commit)
└── gmail_tokens/                # ❌ Gmail tokens (NEVER commit)
```

## Setup Instructions

### 1. Obtain Google OAuth Credentials

Follow the guide: `docs/OAUTH_SETUP.md`

**Summary:**
1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project (or select existing)
3. Enable APIs:
   - Gmail API
   - Google Drive API
4. Create OAuth 2.0 Client ID:
   - Application type: Desktop app
   - Download JSON file
5. Rename downloaded file to: `client_secret_YOUR_PROJECT_ID.json`
6. Place it in this directory (`config/oauth/`)

### 2. First Run

When you run JARVIS for the first time with Gmail/Drive tools:
1. It will open a browser for OAuth consent
2. Authorize the application
3. Tokens will be saved automatically in subdirectories

### 3. Security Notes

- **`.gitignore` blocks all credentials** - they won't be committed accidentally
- **Credentials are project-specific** - share `.env.example`, not `.env`
- **Revoke access** if credentials are exposed: [Google Account Permissions](https://myaccount.google.com/permissions)

## File Formats

### `client_secret_*.json` (Google OAuth Client)
```json
{
  "installed": {
    "client_id": "YOUR_CLIENT_ID.apps.googleusercontent.com",
    "client_secret": "GOCSPX-YOUR_SECRET_HEREXXXX",
    "redirect_uris": ["http://localhost"],
    ...
  }
}
```

### `*_credentials/*.json` (Per-account credentials)
Auto-generated after OAuth flow completes.

### `*_tokens/*.pickle` (Access tokens)
Auto-generated refresh tokens (deleted on revoke).

---

**Last updated:** 2025-05-04
**Related docs:** `docs/OAUTH_SETUP.md`, `docs/GMAIL_USUARIO_FINAL.md`
