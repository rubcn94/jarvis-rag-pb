"""
OAuth 2.0 Setup Wizard - Graphical Interface
=============================================

User-friendly wizard for setting up Google and GitHub OAuth.
NO terminal commands required - everything is GUI-based.
"""

import json
import os
import sys
import webbrowser
from pathlib import Path

from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication, QWizard, QWizardPage, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QLineEdit, QFileDialog, QTextEdit,
    QMessageBox, QProgressBar
)


class GoogleSetupPage(QWizardPage):
    """Page 1: Google OAuth setup."""

    def __init__(self):
        super().__init__()
        self.setTitle("Conectar Google (Gmail + Drive)")
        self.setSubTitle("Necesitas credenciales OAuth 2.0 de Google Cloud Console")

        layout = QVBoxLayout()

        # Instructions
        instructions = QLabel(
            "<h3>Paso 1: Obtener credenciales OAuth</h3>"
            "<p>Vamos a abrir Google Cloud Console automáticamente.</p>"
            "<p>Sigue estos pasos:</p>"
            "<ol>"
            "<li>Crea un proyecto nuevo (o selecciona uno existente)</li>"
            "<li>Habilita Gmail API y Drive API</li>"
            "<li>Configura OAuth Consent Screen (External)</li>"
            "<li>Crea credenciales: OAuth client ID → Desktop app</li>"
            "<li>Descarga el archivo JSON</li>"
            "</ol>"
        )
        instructions.setWordWrap(True)
        layout.addWidget(instructions)

        # Button to open Google Cloud Console
        btn_open = QPushButton("🌐 Abrir Google Cloud Console")
        btn_open.clicked.connect(self._open_google_cloud)
        layout.addWidget(btn_open)

        # File selector
        layout.addWidget(QLabel("<b>Paso 2: Selecciona el archivo JSON descargado:</b>"))

        file_layout = QHBoxLayout()
        self.file_path = QLineEdit()
        self.file_path.setPlaceholderText("client_secret_xxxxx.json")
        self.file_path.setReadOnly(True)
        file_layout.addWidget(self.file_path)

        btn_browse = QPushButton("📁 Buscar...")
        btn_browse.clicked.connect(self._browse_file)
        file_layout.addWidget(btn_browse)

        layout.addLayout(file_layout)

        # Register field for wizard
        self.registerField("google_creds_path*", self.file_path)

        self.setLayout(layout)

    def _open_google_cloud(self):
        """Open Google Cloud Console in browser."""
        webbrowser.open("https://console.cloud.google.com/apis/credentials")
        QMessageBox.information(
            self,
            "Google Cloud Console",
            "Se ha abierto Google Cloud Console en tu navegador.\n\n"
            "Sigue las instrucciones de arriba y descarga el archivo JSON.\n\n"
            "Cuando lo tengas, haz clic en 'Buscar...' para seleccionarlo."
        )

    def _browse_file(self):
        """Browse for credentials JSON file."""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Selecciona el archivo de credenciales OAuth",
            str(Path.home() / "Downloads"),
            "JSON Files (*.json)"
        )

        if file_path:
            # Validate JSON
            try:
                with open(file_path, 'r') as f:
                    creds = json.load(f)

                if 'installed' not in creds and 'web' not in creds:
                    QMessageBox.warning(
                        self,
                        "Archivo inválido",
                        "Este no parece ser un archivo de credenciales OAuth válido.\n\n"
                        "Asegúrate de descargar 'OAuth client ID' (no API Key)."
                    )
                    return

                self.file_path.setText(file_path)

            except json.JSONDecodeError:
                QMessageBox.warning(
                    self,
                    "Archivo inválido",
                    "El archivo no es un JSON válido."
                )
            except Exception as e:
                QMessageBox.warning(
                    self,
                    "Error",
                    f"No se pudo leer el archivo:\n\n{str(e)}"
                )


class GitHubSetupPage(QWizardPage):
    """Page 2: GitHub token setup."""

    def __init__(self):
        super().__init__()
        self.setTitle("Conectar GitHub")
        self.setSubTitle("Necesitas un Personal Access Token (PAT)")

        layout = QVBoxLayout()

        # Instructions
        instructions = QLabel(
            "<h3>Paso 1: Crear token de GitHub</h3>"
            "<p>Vamos a abrir GitHub automáticamente para que crees un token.</p>"
            "<p>Configura estos permisos:</p>"
            "<ul>"
            "<li><b>repo</b> (acceso completo a repositorios)</li>"
            "<li><b>workflow</b> (actualizar workflows)</li>"
            "<li><b>gist</b> (crear gists)</li>"
            "</ul>"
        )
        instructions.setWordWrap(True)
        layout.addWidget(instructions)

        # Button to open GitHub
        btn_open = QPushButton("🌐 Abrir GitHub Token Settings")
        btn_open.clicked.connect(self._open_github)
        layout.addWidget(btn_open)

        # Token input
        layout.addWidget(QLabel("<b>Paso 2: Pega el token aquí:</b>"))

        token_layout = QHBoxLayout()
        self.token_input = QLineEdit()
        self.token_input.setPlaceholderText("ghp_... o github_pat_...")
        self.token_input.setEchoMode(QLineEdit.EchoMode.Password)
        token_layout.addWidget(self.token_input)

        btn_show = QPushButton("👁")
        btn_show.setCheckable(True)
        btn_show.setFixedWidth(40)
        btn_show.toggled.connect(
            lambda checked: self.token_input.setEchoMode(
                QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password
            )
        )
        token_layout.addWidget(btn_show)

        layout.addLayout(token_layout)

        # Register field
        self.registerField("github_token*", self.token_input)

        self.setLayout(layout)

    def _open_github(self):
        """Open GitHub token creation page."""
        webbrowser.open("https://github.com/settings/tokens/new")
        QMessageBox.information(
            self,
            "GitHub Token",
            "Se ha abierto GitHub en tu navegador.\n\n"
            "1. Dale un nombre al token (ej: 'JARVIS')\n"
            "2. Selecciona los scopes: repo, workflow, gist\n"
            "3. Genera el token y cópialo\n"
            "4. Pégalo aquí abajo\n\n"
            "⚠️ Solo se mostrará UNA VEZ, guárdalo bien."
        )

    def validatePage(self):
        """Validate token format."""
        token = self.token_input.text().strip()

        if not token:
            QMessageBox.warning(self, "Error", "El token no puede estar vacío.")
            return False

        if not (token.startswith('ghp_') or token.startswith('github_pat_')):
            result = QMessageBox.question(
                self,
                "Token sospechoso",
                "El token no tiene el formato esperado.\n\n"
                "Normalmente empieza con 'ghp_' o 'github_pat_'.\n\n"
                "¿Continuar de todos modos?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            return result == QMessageBox.StandardButton.Yes

        return True


class SetupProgressPage(QWizardPage):
    """Page 3: Setup progress and testing."""

    def __init__(self):
        super().__init__()
        self.setTitle("Configurando OAuth...")
        self.setSubTitle("Guardando credenciales y probando conexión")

        layout = QVBoxLayout()

        self.log = QTextEdit()
        self.log.setReadOnly(True)
        layout.addWidget(self.log)

        self.progress = QProgressBar()
        self.progress.setRange(0, 0)  # Indeterminate
        layout.addWidget(self.progress)

        self.setLayout(layout)

    def initializePage(self):
        """Run setup when page loads."""
        self.log.clear()
        self._log("Iniciando configuración OAuth...\n")

        # Get values from previous pages
        google_creds = self.field("google_creds_path")
        github_token = self.field("github_token")

        # Setup Google
        if google_creds:
            self._setup_google(google_creds)

        # Setup GitHub
        if github_token:
            self._setup_github(github_token)

        self.progress.setRange(0, 100)
        self.progress.setValue(100)
        self._log("\n✅ Configuración completada")

    def _setup_google(self, creds_path):
        """Setup Google credentials."""
        self._log("\n📧 Configurando Google (Gmail + Drive)...")

        try:
            # Create config directory
            config_dir = Path(__file__).parent / 'config'
            config_dir.mkdir(exist_ok=True)

            # Copy credentials to both gmail and gdrive
            gmail_creds = config_dir / 'gmail_credentials.json'
            gdrive_creds = config_dir / 'gdrive_credentials.json'

            with open(creds_path, 'r') as src:
                content = src.read()
                gmail_creds.write_text(content)
                gdrive_creds.write_text(content)

            self._log(f"   ✅ Credenciales guardadas en:\n      {gmail_creds}")
            self._log(f"      {gdrive_creds}")

        except Exception as e:
            self._log(f"   ❌ Error: {str(e)}")

    def _setup_github(self, token):
        """Setup GitHub token."""
        self._log("\n🐙 Configurando GitHub...")

        try:
            # Create .jarvis directory
            jarvis_dir = Path.home() / '.jarvis'
            jarvis_dir.mkdir(exist_ok=True)

            # Save to .env
            env_file = jarvis_dir / '.env'

            # Read existing vars
            env_vars = {}
            if env_file.exists():
                with open(env_file, 'r') as f:
                    for line in f:
                        if '=' in line and not line.startswith('#'):
                            key, val = line.strip().split('=', 1)
                            env_vars[key] = val

            # Update token
            env_vars['GITHUB_TOKEN'] = token

            # Write back
            with open(env_file, 'w') as f:
                f.write("# JARVIS Environment Variables\n")
                f.write("# Auto-generated by OAuth Wizard\n\n")
                for key, val in env_vars.items():
                    f.write(f"{key}={val}\n")

            self._log(f"   ✅ Token guardado en:\n      {env_file}")

            # Test connection
            os.environ['GITHUB_TOKEN'] = token
            self._test_github_connection()

        except Exception as e:
            self._log(f"   ❌ Error: {str(e)}")

    def _test_github_connection(self):
        """Test GitHub connection."""
        self._log("\n   Probando conexión con GitHub...")

        try:
            from jarvis.tools.builtin.github_oauth_tool import GitHubOAuthTool

            github = GitHubOAuthTool()
            result = github.execute(operation="list_repos", max_results=3)

            if result.success:
                repos = result.data['repos']
                self._log(f"   ✅ Conectado! Encontrados {result.data['count']} repos:")
                for repo in repos[:3]:
                    self._log(f"      • {repo['name']}")
            else:
                self._log(f"   ⚠️ Token guardado pero prueba falló:\n      {result.error}")

        except Exception as e:
            self._log(f"   ⚠️ No se pudo probar la conexión:\n      {str(e)}")

    def _log(self, message):
        """Add message to log."""
        self.log.append(message)
        QApplication.processEvents()  # Update UI


class FinalPage(QWizardPage):
    """Page 4: Final instructions."""

    def __init__(self):
        super().__init__()
        self.setTitle("✅ Configuración completada")
        self.setSubTitle("Ya puedes usar JARVIS con Google y GitHub")

        layout = QVBoxLayout()

        summary = QLabel(
            "<h3>¡Todo listo! 🎉</h3>"
            "<p>JARVIS está configurado para acceder a:</p>"
            "<ul>"
            "<li><b>Gmail:</b> Leer y enviar emails</li>"
            "<li><b>Google Drive:</b> Descargar documentos para RAG</li>"
            "<li><b>GitHub:</b> Gestionar repositorios, PRs, issues</li>"
            "</ul>"
            "<h4>Próximos pasos:</h4>"
            "<ol>"
            "<li>Cierra este asistente</li>"
            "<li>En la app principal, haz clic en 'Conectar Google'</li>"
            "<li>Se abrirá el navegador para autorizar (solo una vez)</li>"
            "<li>¡Disfruta de JARVIS con OAuth 2.0!</li>"
            "</ol>"
            "<p><i>Los tokens se renovarán automáticamente cuando expiren.</i></p>"
        )
        summary.setWordWrap(True)
        layout.addWidget(summary)

        self.setLayout(layout)


class OAuthWizard(QWizard):
    """Main OAuth setup wizard."""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowTitle("JARVIS - Configuración OAuth 2.0")
        self.setWizardStyle(QWizard.WizardStyle.ModernStyle)
        self.setMinimumSize(600, 500)

        # Add pages
        self.addPage(GoogleSetupPage())
        self.addPage(GitHubSetupPage())
        self.addPage(SetupProgressPage())
        self.addPage(FinalPage())

        # Customize buttons
        self.setButtonText(QWizard.WizardButton.FinishButton, "Finalizar")
        self.setButtonText(QWizard.WizardButton.NextButton, "Siguiente")
        self.setButtonText(QWizard.WizardButton.BackButton, "Atrás")
        self.setButtonText(QWizard.WizardButton.CancelButton, "Cancelar")


def main():
    """Run wizard standalone."""
    app = QApplication(sys.argv)
    wizard = OAuthWizard()
    wizard.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
