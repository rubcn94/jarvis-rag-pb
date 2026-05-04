#!/usr/bin/env python3
"""JARVIS Gmail Cleaner - Interfaz Simple para Usuarios Finales.

USO:
    python jarvis_gmail_simple.py

FEATURES:
    - Añadir cuentas Gmail (OAuth automático)
    - Limpiar spam + papelera (1 click)
    - Ver cuentas configuradas
    - Eliminar cuentas
"""

import logging
import pickle
import sys
from pathlib import Path

# Setup path
sys.path.insert(0, str(Path(__file__).parent))

from jarvis.tools.builtin.gmail_cleaner_tool import GmailCleanerTool

# Configuración simple
logging.basicConfig(
    level=logging.INFO,
    format='[%(levelname)s] %(message)s'
)
logger = logging.getLogger(__name__)


def clear_screen():
    """Limpiar pantalla."""
    import os
    os.system('cls' if os.name == 'nt' else 'clear')


def print_header():
    """Mostrar encabezado."""
    print("\n" + "=" * 60)
    print("  JARVIS - Gmail Cleaner")
    print("=" * 60 + "\n")


def print_menu():
    """Mostrar menú principal."""
    print("\n¿Qué quieres hacer?\n")
    print("  [1] 🧹 Limpiar SPAM y PAPELERA de todas las cuentas")
    print("  [2] ➕ Añadir cuenta Gmail")
    print("  [3] 📋 Ver cuentas configuradas")
    print("  [4] ❌ Eliminar cuenta")
    print("  [5] 🚪 Salir")
    print()


def list_accounts():
    """Listar cuentas configuradas."""
    tool = GmailCleanerTool()
    accounts = tool._get_configured_accounts()

    if not accounts:
        print("\n⚠️  No hay cuentas configuradas todavía.")
        print("   Usa la opción [2] para añadir una cuenta.\n")
        return []

    print(f"\n📧 Cuentas configuradas ({len(accounts)}):\n")
    for i, email in enumerate(accounts, 1):
        # Verificar si tiene token
        token_file = Path(__file__).parent / 'gmail_tokens' / f"{email}.pickle"
        status = "✅ Conectada" if token_file.exists() else "⚠️  Sin autorizar"
        print(f"  {i}. {email:40s} {status}")
    print()

    return accounts


def add_account():
    """Añadir nueva cuenta Gmail."""
    print("\n" + "=" * 60)
    print("  Añadir Cuenta Gmail")
    print("=" * 60 + "\n")

    email = input("📧 Email de Gmail: ").strip()

    if not email or '@' not in email:
        print("❌ Email inválido")
        return

    # Verificar si ya existe
    creds_file = Path(__file__).parent / 'gmail_credentials' / f"{email}.json"

    if creds_file.exists():
        print(f"\n✅ La cuenta {email} ya está configurada.")

        # Verificar si necesita autorización
        token_file = Path(__file__).parent / 'gmail_tokens' / f"{email}.pickle"
        if not token_file.exists():
            print("⚠️  Pero necesita autorización...")
            authorize_account(email)
    else:
        print("\n⚠️  ERROR: Esta cuenta necesita credenciales OAuth.")
        print("\nPara añadir una cuenta nueva:")
        print("1. Copia las credenciales OAuth a:")
        print(f"   gmail_credentials/{email}.json")
        print("\n2. O usa una cuenta ya configurada:\n")
        list_accounts()


def authorize_account(email: str):
    """Autorizar cuenta Gmail (forzar OAuth flow)."""
    print(f"\n🔐 Autorizando {email}...")
    print("\nSe abrirá tu navegador para autorizar el acceso.")
    print("Autoriza y cierra el navegador cuando termine.\n")

    input("Presiona ENTER para continuar...")

    try:
        tool = GmailCleanerTool()
        service = tool._get_gmail_service(email)

        # Verificar que funciona
        profile = service.users().getProfile(userId='me').execute()
        actual_email = profile.get('emailAddress')

        print(f"\n✅ Autorización exitosa: {actual_email}\n")

    except Exception as e:
        print(f"\n❌ Error: {e}\n")


def quick_clean():
    """Limpieza rápida de todas las cuentas."""
    print("\n" + "=" * 60)
    print("  Limpieza Rápida - SPAM y PAPELERA")
    print("=" * 60 + "\n")

    tool = GmailCleanerTool()
    accounts = tool._get_configured_accounts()

    if not accounts:
        print("⚠️  No hay cuentas configuradas.")
        print("   Añade una cuenta primero (opción [2]).\n")
        return

    print(f"🧹 Limpiando {len(accounts)} cuenta(s)...\n")

    for i, email in enumerate(accounts, 1):
        print(f"[{i}/{len(accounts)}] Procesando {email}...")

        try:
            result = tool.execute(operation="clean_account", email=email)

            if result.success:
                # Parsear resultado
                lines = result.data.split('\n')
                for line in lines[1:]:  # Skip primera línea (✅ Account cleaned)
                    if line.strip():
                        print(f"    {line}")
            else:
                print(f"    ❌ Error: {result.error}")

        except Exception as e:
            print(f"    ❌ Error: {e}")

        print()

    print("✅ Limpieza completada!\n")


def delete_account():
    """Eliminar cuenta configurada."""
    accounts = list_accounts()

    if not accounts:
        return

    try:
        choice = input("Número de cuenta a eliminar (0 = cancelar): ").strip()

        if choice == '0':
            print("❌ Cancelado\n")
            return

        idx = int(choice) - 1

        if idx < 0 or idx >= len(accounts):
            print("❌ Opción inválida\n")
            return

        email = accounts[idx]

        # Confirmar
        confirm = input(f"\n⚠️  ¿Eliminar {email}? (s/n): ").strip().lower()

        if confirm != 's':
            print("❌ Cancelado\n")
            return

        # Eliminar archivos
        creds_file = Path(__file__).parent / 'gmail_credentials' / f"{email}.json"
        token_file = Path(__file__).parent / 'gmail_tokens' / f"{email}.pickle"

        if creds_file.exists():
            creds_file.unlink()

        if token_file.exists():
            token_file.unlink()

        print(f"\n✅ Cuenta {email} eliminada\n")

    except ValueError:
        print("❌ Opción inválida\n")
    except Exception as e:
        print(f"❌ Error: {e}\n")


def main():
    """Función principal."""
    try:
        while True:
            clear_screen()
            print_header()
            print_menu()

            choice = input("Opción: ").strip()

            if choice == '1':
                quick_clean()
                input("\nPresiona ENTER para continuar...")

            elif choice == '2':
                add_account()
                input("\nPresiona ENTER para continuar...")

            elif choice == '3':
                list_accounts()
                input("\nPresiona ENTER para continuar...")

            elif choice == '4':
                delete_account()
                input("\nPresiona ENTER para continuar...")

            elif choice == '5':
                print("\n👋 Hasta luego!\n")
                break

            else:
                print("❌ Opción inválida")
                input("\nPresiona ENTER para continuar...")

    except KeyboardInterrupt:
        print("\n\n👋 Hasta luego!\n")
        sys.exit(0)


if __name__ == "__main__":
    main()
