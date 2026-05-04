"""Gmail Cleaner UI Widget for RAG Desktop."""

import json
from pathlib import Path

from PyQt6.QtCore import QThread, pyqtSignal, Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from jarvis.tools.builtin.gmail_cleaner_tool import GmailCleanerTool, GMAIL_CREDENTIALS_DIR


class GmailCleanerWorker(QThread):
    """Worker thread for Gmail cleaning operations."""

    log_message = pyqtSignal(str)
    finished = pyqtSignal(dict)

    def __init__(self, operation: str, params: dict = None):
        super().__init__()
        self.operation = operation
        self.params = params or {}
        self.tool = GmailCleanerTool()

    def run(self):
        """Execute cleaning operation."""
        try:
            self.log_message.emit(f"[INFO] Starting {self.operation}...")

            result = self.tool.execute(operation=self.operation, **self.params)

            if result.success:
                message = result.data if result.data else "Operation completed successfully"
                self.log_message.emit(f"[SUCCESS] {message}")
                self.finished.emit({'success': True, 'output': message})
            else:
                error_msg = result.error if result.error else "Unknown error"
                self.log_message.emit(f"[ERROR] {error_msg}")
                self.finished.emit({'success': False, 'output': error_msg})

        except Exception as e:
            error_msg = f"Error: {str(e)}"
            self.log_message.emit(f"[ERROR] {error_msg}")
            self.finished.emit({'success': False, 'output': error_msg})


class GmailCleanerWidget(QWidget):
    """Gmail Cleaner UI widget."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.tool = GmailCleanerTool()
        self.worker = None
        self.init_ui()
        self.refresh_accounts()

    def init_ui(self):
        """Initialize UI."""
        layout = QVBoxLayout(self)

        # Header
        header = QLabel("📧 Gmail Cleaner - Multi-Account Email Management")
        header.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(header)

        # Accounts section
        accounts_group = QGroupBox("Configured Accounts")
        accounts_layout = QVBoxLayout()

        self.accounts_list = QListWidget()
        self.accounts_list.setMaximumHeight(120)
        accounts_layout.addWidget(self.accounts_list)

        # Account management buttons
        account_btn_layout = QHBoxLayout()

        add_account_btn = QPushButton("➕ Add Gmail Account")
        add_account_btn.clicked.connect(self.add_account)
        account_btn_layout.addWidget(add_account_btn)

        refresh_btn = QPushButton("🔄 Refresh Accounts")
        refresh_btn.clicked.connect(self.refresh_accounts)
        account_btn_layout.addWidget(refresh_btn)

        accounts_layout.addLayout(account_btn_layout)
        accounts_group.setLayout(accounts_layout)
        layout.addWidget(accounts_group)

        # Settings section - HORIZONTAL
        settings_group = QGroupBox("Cleaning Settings")
        settings_layout = QHBoxLayout()

        self.clean_spam_check = QCheckBox("Spam")
        self.clean_spam_check.setChecked(True)
        settings_layout.addWidget(self.clean_spam_check)

        self.clean_trash_check = QCheckBox("Trash")
        self.clean_trash_check.setChecked(True)
        settings_layout.addWidget(self.clean_trash_check)

        self.delete_promos_check = QCheckBox("Promotions")
        self.delete_promos_check.setChecked(False)
        settings_layout.addWidget(self.delete_promos_check)

        settings_layout.addWidget(QLabel(" | Days old:"))
        self.days_spin = QSpinBox()
        self.days_spin.setMinimum(0)
        self.days_spin.setMaximum(365)
        self.days_spin.setValue(0)
        self.days_spin.setFixedWidth(60)
        settings_layout.addWidget(self.days_spin)

        settings_layout.addStretch()

        settings_group.setLayout(settings_layout)
        layout.addWidget(settings_group)

        # Custom Filters section - TODO EN 1 FILA
        filters_group = QGroupBox("🔍 Custom Filters")
        filters_layout = QHBoxLayout()

        from PyQt6.QtWidgets import QLineEdit

        filters_layout.addWidget(QLabel("from:"))
        self.filter_from = QLineEdit()
        self.filter_from.setPlaceholderText("sender@example.com")
        filters_layout.addWidget(self.filter_from)

        filters_layout.addWidget(QLabel("subject:"))
        self.filter_subject = QLineEdit()
        self.filter_subject.setPlaceholderText("[your-org/your-repo] Run failed:")
        filters_layout.addWidget(self.filter_subject)

        filters_layout.addWidget(QLabel("custom:"))
        self.filter_custom = QLineEdit()
        self.filter_custom.setPlaceholderText("category:promotions, is:unread, etc.")
        filters_layout.addWidget(self.filter_custom)

        filters_group.setLayout(filters_layout)
        layout.addWidget(filters_group)

        # Action buttons
        actions_group = QGroupBox("Actions")
        actions_layout = QVBoxLayout()

        # Quick Delete button (prominent)
        self.quick_delete_btn = QPushButton("⚡ DELETE SPAM & TRASH NOW")
        self.quick_delete_btn.setFont(QFont("Arial", 12, QFont.Weight.Bold))
        self.quick_delete_btn.setMinimumHeight(50)
        self.quick_delete_btn.setStyleSheet("""
            QPushButton {
                background-color: #dc3545;
                color: white;
                border: none;
                border-radius: 8px;
            }
            QPushButton:hover {
                background-color: #c82333;
            }
            QPushButton:pressed {
                background-color: #bd2130;
            }
            QPushButton:disabled {
                background-color: #cccccc;
            }
        """)
        self.quick_delete_btn.clicked.connect(self.quick_delete)
        actions_layout.addWidget(self.quick_delete_btn)

        # Other action buttons
        btn_row = QHBoxLayout()

        test_btn = QPushButton("🔍 TEST Filter")
        test_btn.setMinimumHeight(40)
        test_btn.clicked.connect(self.test_filter)
        btn_row.addWidget(test_btn)

        self.clean_selected_btn = QPushButton("🎯 Clean Selected Account")
        self.clean_selected_btn.setMinimumHeight(40)
        self.clean_selected_btn.clicked.connect(self.clean_selected)
        btn_row.addWidget(self.clean_selected_btn)

        self.full_clean_btn = QPushButton("🧹 Full Clean All Accounts")
        self.full_clean_btn.setMinimumHeight(40)
        self.full_clean_btn.clicked.connect(self.full_clean)
        btn_row.addWidget(self.full_clean_btn)

        actions_layout.addLayout(btn_row)
        actions_group.setLayout(actions_layout)
        layout.addWidget(actions_group)

        # Log section
        log_group = QGroupBox("Activity Log")
        log_layout = QVBoxLayout()

        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setFont(QFont("Courier New", 9))
        self.log_text.setMaximumHeight(200)
        log_layout.addWidget(self.log_text)

        clear_log_btn = QPushButton("🗑️ Clear Log")
        clear_log_btn.clicked.connect(lambda: self.log_text.clear())
        log_layout.addWidget(clear_log_btn)

        log_group.setLayout(log_layout)
        layout.addWidget(log_group)

        layout.addStretch()

    def refresh_accounts(self):
        """Refresh accounts list."""
        self.accounts_list.clear()
        accounts = self._get_configured_accounts()

        if not accounts:
            self.accounts_list.addItem("⚠️ No accounts configured")
            self.log("No Gmail accounts found. Add credentials to gmail_credentials/ folder.")
        else:
            for email in accounts:
                self.accounts_list.addItem(f"✅ {email}")
            self.log(f"Found {len(accounts)} configured account(s)")

    def _get_configured_accounts(self) -> list[str]:
        """Get list of configured Gmail accounts."""
        accounts = []
        for creds_file in GMAIL_CREDENTIALS_DIR.glob("*.json"):
            if creds_file.stem != "credentials.example":
                accounts.append(creds_file.stem)
        return accounts

    def _build_custom_query(self) -> str:
        """Build custom Gmail search query from filters."""
        query_parts = []

        # From filter
        if self.filter_from.text().strip():
            query_parts.append(f"from:{self.filter_from.text().strip()}")

        # Subject filter
        if self.filter_subject.text().strip():
            subject_text = self.filter_subject.text().strip()
            query_parts.append(f"subject:{subject_text}")

        # Custom filter (anything user wants)
        if self.filter_custom.text().strip():
            query_parts.append(self.filter_custom.text().strip())

        query = " ".join(query_parts)

        if query:
            self.log(f"🔍 Custom filter: {query}")

        return query

    def add_account(self):
        """Add new Gmail account - directly opens browser."""
        import json
        import pickle
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build

        # Use shared OAuth credentials (embedded)
        SHARED_CREDENTIALS = {
            "installed": {
                "client_id": "YOUR_CLIENT_ID.apps.googleusercontent.com",
                "project_id": "gmailcleaner-493709",
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
                "client_secret": "GOCSPX-YOUR_SECRET_HERE",
                "redirect_uris": ["http://localhost"]
            }
        }

        SCOPES = ['https://mail.google.com/']

        self.log("Opening browser for Google authorization...")

        try:
            # Create temp credentials file
            import tempfile
            with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as temp_file:
                json.dump(SHARED_CREDENTIALS, temp_file)
                temp_creds_path = temp_file.name

            # Run OAuth flow - browser opens automatically
            flow = InstalledAppFlow.from_client_secrets_file(
                temp_creds_path,
                SCOPES
            )
            creds = flow.run_local_server(port=0)

            # Get email from authorized account
            service = build('gmail', 'v1', credentials=creds)
            profile = service.users().getProfile(userId='me').execute()
            email = profile.get('emailAddress')

            # Save credentials
            GMAIL_CREDENTIALS_DIR.mkdir(parents=True, exist_ok=True)
            creds_file = GMAIL_CREDENTIALS_DIR / f"{email}.json"
            with open(creds_file, 'w') as f:
                json.dump(SHARED_CREDENTIALS, f)

            # Save token
            from pathlib import Path
            token_dir = Path(__file__).parent / 'gmail_tokens'
            token_dir.mkdir(exist_ok=True)
            token_file = token_dir / f"{email}.pickle"

            with open(token_file, 'wb') as f:
                pickle.dump(creds, f)

            # Cleanup temp file
            import os
            try:
                os.unlink(temp_creds_path)
            except:
                pass

            self.log(f"✅ Successfully added: {email}")
            QMessageBox.information(self, "Success", f"✅ Account added:\n{email}")
            self.refresh_accounts()

        except Exception as e:
            self.log(f"❌ Error: {str(e)}")
            QMessageBox.critical(self, "Error", f"Failed to add account:\n{str(e)}")


    def log(self, message: str):
        """Add message to log."""
        from datetime import datetime
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.append(f"[{timestamp}] {message}")

    def disable_buttons(self):
        """Disable all action buttons."""
        self.quick_delete_btn.setEnabled(False)
        self.clean_selected_btn.setEnabled(False)
        self.full_clean_btn.setEnabled(False)

    def enable_buttons(self):
        """Enable all action buttons."""
        self.quick_delete_btn.setEnabled(True)
        self.clean_selected_btn.setEnabled(True)
        self.full_clean_btn.setEnabled(True)

    def quick_delete(self):
        """Quick delete spam and trash."""
        accounts = self._get_configured_accounts()
        if not accounts:
            QMessageBox.warning(self, "Warning", "No Gmail accounts configured.")
            return

        reply = QMessageBox.question(
            self,
            "Quick Delete",
            f"⚡ DELETE SPAM & TRASH NOW\n\n"
            f"This will permanently delete:\n"
            f"• All SPAM emails\n"
            f"• All TRASH emails\n\n"
            f"From {len(accounts)} account(s)\n\n"
            f"Continue?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.No:
            return

        self.disable_buttons()
        self.log("=" * 50)
        self.log("⚡ QUICK DELETE - Starting...")

        self.worker = GmailCleanerWorker("quick_clean")
        self.worker.log_message.connect(self.log)
        self.worker.finished.connect(self.on_operation_finished)
        self.worker.start()

    def test_filter(self):
        """Test filter without deleting (count only)."""
        selected_items = self.accounts_list.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "Warning", "Please select an account to test.")
            return

        # Extract email
        email = selected_items[0].text().replace("✅ ", "").strip()

        custom_query = self._build_custom_query()
        if not custom_query:
            QMessageBox.warning(self, "Warning", "No filters set. Add filters first.")
            return

        self.log("=" * 50)
        self.log(f"🔍 Testing filter on {email}...")

        params = {
            'email': email,
            'days_old': self.days_spin.value(),
            'custom_query': custom_query
        }

        self.worker = GmailCleanerWorker("test_filter", params)
        self.worker.log_message.connect(self.log)
        self.worker.finished.connect(self.on_operation_finished)
        self.worker.start()

    def clean_selected(self):
        """Clean selected account."""
        selected_items = self.accounts_list.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "Warning", "Please select an account to clean.")
            return

        # Extract email from "✅ email@gmail.com" format
        email = selected_items[0].text().replace("✅ ", "").strip()

        self.disable_buttons()
        self.log("=" * 50)
        self.log(f"🎯 Cleaning selected account: {email}")

        params = {
            'email': email,
            'clean_spam': self.clean_spam_check.isChecked(),
            'clean_trash': self.clean_trash_check.isChecked(),
            'delete_promotions': self.delete_promos_check.isChecked(),
            'days_old': self.days_spin.value(),
            'custom_query': self._build_custom_query()
        }

        self.worker = GmailCleanerWorker("clean_account", params)
        self.worker.log_message.connect(self.log)
        self.worker.finished.connect(self.on_operation_finished)
        self.worker.start()

    def full_clean(self):
        """Full clean all accounts."""
        accounts = self._get_configured_accounts()
        if not accounts:
            QMessageBox.warning(self, "Warning", "No Gmail accounts configured.")
            return

        self.disable_buttons()
        self.log("=" * 50)
        self.log(f"🧹 Full clean starting ({len(accounts)} accounts)...")

        params = {
            'clean_spam': self.clean_spam_check.isChecked(),
            'clean_trash': self.clean_trash_check.isChecked(),
            'delete_promotions': self.delete_promos_check.isChecked(),
            'days_old': self.days_spin.value(),
            'custom_query': self._build_custom_query()
        }

        self.worker = GmailCleanerWorker("full_clean", params)
        self.worker.log_message.connect(self.log)
        self.worker.finished.connect(self.on_operation_finished)
        self.worker.start()

    def on_operation_finished(self, result: dict):
        """Handle operation completion."""
        self.enable_buttons()
        self.log("=" * 50)

        if result['success']:
            QMessageBox.information(self, "Success", "✅ Operation completed successfully!")
        else:
            QMessageBox.critical(self, "Error", f"❌ Operation failed:\n{result['output']}")
