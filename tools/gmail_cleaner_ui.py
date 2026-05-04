#!/usr/bin/env python3
"""JARVIS Gmail Cleaner - Interfaz Gráfica para Usuarios Finales.

UI simple con botones para:
- Limpiar SPAM y PAPELERA (1 click)
- Añadir/Eliminar cuentas Gmail
- Descargar fotos de Google Drive
"""

import logging
import sys
import threading
from pathlib import Path
from tkinter import (
    Button,
    Frame,
    Label,
    Listbox,
    Scrollbar,
    StringVar,
    Tk,
    messagebox,
    simpledialog,
)

# Setup path
sys.path.insert(0, str(Path(__file__).parent))

from jarvis.tools.builtin.gmail_cleaner_tool import GmailCleanerTool
from jarvis.tools.builtin.drive_bulk_download_tool import DriveBulkDownloadTool

# Configuración logging
logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] %(levelname)s: %(message)s',
    handlers=[
        logging.FileHandler('gmail_cleaner_ui.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class GmailCleanerUI:
    """Interfaz gráfica para Gmail Cleaner."""

    def __init__(self, root):
        self.root = root
        self.root.title("JARVIS - Gmail & Drive Manager")
        self.root.geometry("700x600")
        self.root.resizable(False, False)

        # Herramientas
        self.gmail_tool = GmailCleanerTool()
        self.drive_tool = DriveBulkDownloadTool()

        # Variables
        self.status_var = StringVar(value="Listo")

        # Crear UI
        self._create_ui()

        # Cargar cuentas al inicio
        self.refresh_accounts()

    def _create_ui(self):
        """Crear todos los componentes de la UI."""
        # Header
        header_frame = Frame(self.root, bg="#2c3e50", height=80)
        header_frame.pack(fill="x")
        header_frame.pack_propagate(False)

        title_label = Label(
            header_frame,
            text="🤖 JARVIS - Gmail & Drive Manager",
            font=("Arial", 18, "bold"),
            bg="#2c3e50",
            fg="white"
        )
        title_label.pack(pady=25)

        # Lista de cuentas
        accounts_frame = Frame(self.root)
        accounts_frame.pack(fill="both", expand=True, padx=20, pady=10)

        Label(
            accounts_frame,
            text="📧 Cuentas Gmail Configuradas:",
            font=("Arial", 12, "bold")
        ).pack(anchor="w", pady=5)

        # Listbox con scrollbar
        list_frame = Frame(accounts_frame)
        list_frame.pack(fill="both", expand=True)

        scrollbar = Scrollbar(list_frame)
        scrollbar.pack(side="right", fill="y")

        self.accounts_listbox = Listbox(
            list_frame,
            font=("Consolas", 10),
            height=8,
            yscrollcommand=scrollbar.set
        )
        self.accounts_listbox.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=self.accounts_listbox.yview)

        # Botones de gestión de cuentas
        btn_frame1 = Frame(self.root)
        btn_frame1.pack(fill="x", padx=20, pady=5)

        Button(
            btn_frame1,
            text="➕ Añadir Cuenta Gmail",
            font=("Arial", 11),
            bg="#3498db",
            fg="white",
            width=22,
            height=2,
            command=self.add_account
        ).pack(side="left", padx=5)

        Button(
            btn_frame1,
            text="❌ Eliminar Cuenta",
            font=("Arial", 11),
            bg="#e74c3c",
            fg="white",
            width=22,
            height=2,
            command=self.delete_account
        ).pack(side="left", padx=5)

        Button(
            btn_frame1,
            text="🔄 Actualizar Lista",
            font=("Arial", 11),
            bg="#95a5a6",
            fg="white",
            width=22,
            height=2,
            command=self.refresh_accounts
        ).pack(side="left", padx=5)

        # Separador
        Frame(self.root, height=2, bg="#bdc3c7").pack(fill="x", padx=20, pady=15)

        # Botones principales
        btn_frame2 = Frame(self.root)
        btn_frame2.pack(fill="x", padx=20, pady=10)

        Button(
            btn_frame2,
            text="🧹 LIMPIAR SPAM + PAPELERA",
            font=("Arial", 14, "bold"),
            bg="#27ae60",
            fg="white",
            height=3,
            command=self.quick_clean
        ).pack(fill="x", pady=5)

        Button(
            btn_frame2,
            text="📷 DESCARGAR FOTOS DE DRIVE",
            font=("Arial", 14, "bold"),
            bg="#9b59b6",
            fg="white",
            height=3,
            command=self.download_photos
        ).pack(fill="x", pady=5)

        # Barra de estado
        status_frame = Frame(self.root, bg="#ecf0f1", height=50)
        status_frame.pack(side="bottom", fill="x")
        status_frame.pack_propagate(False)

        Label(
            status_frame,
            textvariable=self.status_var,
            font=("Arial", 10),
            bg="#ecf0f1",
            anchor="w"
        ).pack(fill="x", padx=10, pady=15)

    def refresh_accounts(self):
        """Actualizar lista de cuentas."""
        self.accounts_listbox.delete(0, "end")
        accounts = self.gmail_tool._get_configured_accounts()

        if not accounts:
            self.accounts_listbox.insert(0, "⚠️  No hay cuentas configuradas")
            self.status_var.set("No hay cuentas. Usa 'Añadir Cuenta' para empezar.")
        else:
            for email in accounts:
                # Verificar si tiene token
                token_file = Path(__file__).parent / 'gmail_tokens' / f"{email}.pickle"
                status = "✅" if token_file.exists() else "⚠️"
                self.accounts_listbox.insert("end", f"{status}  {email}")
            self.status_var.set(f"{len(accounts)} cuenta(s) configurada(s)")

    def add_account(self):
        """Añadir nueva cuenta Gmail."""
        email = simpledialog.askstring(
            "Añadir Cuenta",
            "Introduce tu email de Gmail:",
            parent=self.root
        )

        if not email:
            return

        email = email.strip()

        if not email or '@' not in email:
            messagebox.showerror("Error", "Email inválido")
            return

        # Verificar si ya existe
        creds_file = Path(__file__).parent / 'gmail_credentials' / f"{email}.json"

        if not creds_file.exists():
            messagebox.showwarning(
                "Credenciales Necesarias",
                f"Para añadir {email}, necesitas:\n\n"
                f"1. Descargar credenciales OAuth de Google Cloud Console\n"
                f"2. Guardarlas en:\n   gmail_credentials/{email}.json\n\n"
                f"O usa una cuenta ya configurada."
            )
            return

        # Autorizar
        self.status_var.set(f"Autorizando {email}...")
        self.root.update()

        def authorize():
            try:
                service = self.gmail_tool._get_gmail_service(email)
                profile = service.users().getProfile(userId='me').execute()
                actual_email = profile.get('emailAddress')

                self.root.after(0, lambda: self._on_auth_success(actual_email))

            except Exception as e:
                self.root.after(0, lambda: self._on_auth_error(str(e)))

        # Ejecutar en thread separado
        thread = threading.Thread(target=authorize, daemon=True)
        thread.start()

        messagebox.showinfo(
            "Autorización",
            "Se abrirá tu navegador.\n\n"
            "Autoriza el acceso y cierra esta ventana cuando termine."
        )

    def _on_auth_success(self, email):
        """Callback cuando autorización exitosa."""
        messagebox.showinfo("Éxito", f"✅ Cuenta autorizada: {email}")
        self.refresh_accounts()
        self.status_var.set(f"Cuenta {email} añadida correctamente")

    def _on_auth_error(self, error):
        """Callback cuando error en autorización."""
        messagebox.showerror("Error", f"Error al autorizar:\n{error}")
        self.status_var.set("Error al añadir cuenta")

    def delete_account(self):
        """Eliminar cuenta seleccionada."""
        selection = self.accounts_listbox.curselection()

        if not selection:
            messagebox.showwarning("Advertencia", "Selecciona una cuenta primero")
            return

        # Obtener email seleccionado
        selected_text = self.accounts_listbox.get(selection[0])

        if "No hay cuentas" in selected_text:
            return

        # Extraer email (formato: "✅  email@gmail.com")
        email = selected_text.split("  ", 1)[1].strip()

        # Confirmar
        confirm = messagebox.askyesno(
            "Confirmar",
            f"¿Eliminar la cuenta {email}?\n\n"
            "(No borra tu cuenta real, solo la desconecta de JARVIS)"
        )

        if not confirm:
            return

        # Eliminar archivos
        creds_file = Path(__file__).parent / 'gmail_credentials' / f"{email}.json"
        token_file = Path(__file__).parent / 'gmail_tokens' / f"{email}.pickle"

        try:
            if creds_file.exists():
                creds_file.unlink()

            if token_file.exists():
                token_file.unlink()

            messagebox.showinfo("Éxito", f"✅ Cuenta {email} eliminada")
            self.refresh_accounts()
            self.status_var.set(f"Cuenta {email} eliminada")

        except Exception as e:
            messagebox.showerror("Error", f"Error al eliminar:\n{e}")

    def quick_clean(self):
        """Limpiar spam y papelera de todas las cuentas."""
        accounts = self.gmail_tool._get_configured_accounts()

        if not accounts:
            messagebox.showwarning(
                "Sin cuentas",
                "No hay cuentas configuradas.\n\nAñade una cuenta primero."
            )
            return

        # Confirmar
        confirm = messagebox.askyesno(
            "Confirmar Limpieza",
            f"¿Limpiar SPAM y PAPELERA de {len(accounts)} cuenta(s)?\n\n"
            "Esta acción eliminará permanentemente los emails."
        )

        if not confirm:
            return

        self.status_var.set("🧹 Limpiando...")
        self.root.update()

        def clean():
            results = []
            for email in accounts:
                try:
                    result = self.gmail_tool.execute(operation="clean_account", email=email)
                    if result.success:
                        results.append(f"✅ {email}: {result.data}")
                    else:
                        results.append(f"❌ {email}: {result.error}")
                except Exception as e:
                    results.append(f"❌ {email}: {str(e)}")

            summary = "\n\n".join(results)
            self.root.after(0, lambda: self._on_clean_complete(summary))

        # Ejecutar en thread separado
        thread = threading.Thread(target=clean, daemon=True)
        thread.start()

    def _on_clean_complete(self, summary):
        """Callback cuando limpieza completa."""
        messagebox.showinfo("Limpieza Completada", summary)
        self.status_var.set("✅ Limpieza completada")

    def download_photos(self):
        """Descargar fotos de Google Drive."""
        messagebox.showinfo(
            "Descarga de Fotos",
            "Se descargarán todas las fotos de tu Google Drive\n"
            "y se comprimirán en un archivo ZIP.\n\n"
            "Primera vez: Se abrirá el navegador para autorizar Drive.\n\n"
            "Esto puede tardar varios minutos..."
        )

        self.status_var.set("📷 Descargando fotos de Drive...")
        self.root.update()

        def download():
            try:
                result = self.drive_tool.execute(
                    file_type="images",
                    compression_format="zip",
                    max_files=1000
                )

                if result.success:
                    msg = (
                        f"✅ Descarga completada!\n\n"
                        f"📂 Archivo: {result.data['output_file']}\n"
                        f"📷 Fotos: {result.data['downloaded']}\n"
                        f"📦 Tamaño: {result.data['file_size_mb']} MB"
                    )
                    self.root.after(0, lambda: self._on_download_complete(msg))
                else:
                    self.root.after(0, lambda: self._on_download_error(result.error))

            except Exception as e:
                self.root.after(0, lambda: self._on_download_error(str(e)))

        # Ejecutar en thread separado
        thread = threading.Thread(target=download, daemon=True)
        thread.start()

    def _on_download_complete(self, message):
        """Callback cuando descarga completa."""
        messagebox.showinfo("Descarga Completada", message)
        self.status_var.set("✅ Fotos descargadas")

    def _on_download_error(self, error):
        """Callback cuando error en descarga."""
        messagebox.showerror("Error", f"Error al descargar:\n{error}")
        self.status_var.set("❌ Error en descarga")


def main():
    """Función principal."""
    root = Tk()
    app = GmailCleanerUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
