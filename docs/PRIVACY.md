# Privacy Policy - JARVIS AI Assistant

**Last Updated:** April 28, 2026

## Overview
JARVIS is a local AI assistant that runs entirely on your device. We do not collect, store, or transmit your personal data to any external servers.

## Data Collection
JARVIS does **NOT** collect or share any of the following:
- Personal information
- Email content
- Google Drive files
- Google Photos
- Search queries
- Conversation history
- Usage statistics

## Local Storage Only
All data processed by JARVIS remains on your local device:
- OAuth tokens are stored locally in `gdrive_tokens/` and `gmail_tokens/`
- Conversation memory is stored locally in `memory/`
- RAG documents are stored locally in `rag_data/`

## Third-Party Services
JARVIS uses OAuth 2.0 to access Google APIs on your behalf:
- **Gmail API**: To read and manage your emails (read-only access)
- **Google Drive API**: To access your files (read-only access)
- **Google Photos API**: To access your photos (read-only access)

These APIs are accessed **directly from your device** to Google's servers. No intermediary servers are used.

## Data Security
- OAuth credentials are stored securely on your local machine
- All API requests are made over HTTPS
- Tokens are never transmitted to third parties
- You can revoke access at any time via: https://myaccount.google.com/permissions

## Open Source
JARVIS is open source. You can review the code at:
https://github.com/your-username/jarvis-rag

## Contact
For privacy concerns, contact: your-email@gmail.com

## Changes to This Policy
We may update this policy. Check the "Last Updated" date above for the latest version.

---

**Your privacy is our priority. JARVIS is designed to keep your data local and secure.**
