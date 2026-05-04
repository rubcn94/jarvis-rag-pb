#!/usr/bin/env python3
"""Verificación rápida de instalación de JARVIS."""

import sys
from pathlib import Path

def check_module(module_name, package_name=None):
    """Check if a module can be imported."""
    try:
        __import__(module_name)
        return True, None
    except ImportError as e:
        return False, package_name or module_name

def main():
    print("🔍 Verificando instalación de JARVIS...\n")

    errors = []
    warnings = []

    # Critical dependencies
    critical = [
        ("dotenv", "python-dotenv"),
        ("PyQt6", "PyQt6"),
        ("sentence_transformers", "sentence-transformers"),
        ("faiss", "faiss-cpu"),
        ("numpy", "numpy"),
        ("tiktoken", "tiktoken"),
    ]

    # Optional dependencies
    optional = [
        ("openai", "openai"),
        ("anthropic", "anthropic"),
        ("google.auth", "google-auth"),
        ("whisper", "openai-whisper"),
    ]

    print("📦 Dependencias críticas:")
    for module, package in critical:
        ok, pkg = check_module(module, package)
        if ok:
            print(f"  ✅ {package}")
        else:
            print(f"  ❌ {package} - FALTANTE")
            errors.append(f"pip install {pkg}")

    print("\n📦 Dependencias opcionales:")
    for module, package in optional:
        ok, pkg = check_module(module, package)
        if ok:
            print(f"  ✅ {package}")
        else:
            print(f"  ⚠️  {package} - no instalado (opcional)")
            warnings.append(package)

    # Check .env file
    print("\n🔐 Configuración:")
    env_file = Path(".env")
    if env_file.exists():
        print("  ✅ .env existe")

        # Check for Google credentials
        with open(env_file) as f:
            content = f.read()
            if "GOOGLE_CLIENT_ID" in content and "your-client-id-here" not in content:
                print("  ✅ GOOGLE_CLIENT_ID configurado")
            else:
                print("  ⚠️  GOOGLE_CLIENT_ID no configurado")
                warnings.append("Configura GOOGLE_CLIENT_ID en .env")

            if "GOOGLE_CLIENT_SECRET" in content and "your-client-secret-here" not in content:
                print("  ✅ GOOGLE_CLIENT_SECRET configurado")
            else:
                print("  ⚠️  GOOGLE_CLIENT_SECRET no configurado")
                warnings.append("Configura GOOGLE_CLIENT_SECRET en .env")
    else:
        print("  ❌ .env NO existe")
        errors.append("cp .env.example .env")

    # Check jarvis module
    print("\n🤖 Módulo JARVIS:")

    # Check jarvis.__init__ first
    try:
        import jarvis
        print("  ✅ jarvis.__init__ importa correctamente")
    except ImportError as e:
        error_msg = str(e)
        if "base_tool" in error_msg:
            print(f"  ❌ Error: jarvis/__init__.py tiene import incorrecto")
            print(f"     Archivo desactualizado. Ver FIX_INIT.md")
            errors.append("git pull origin master  # O reemplaza jarvis/__init__.py (ver FIX_INIT.md)")
        else:
            print(f"  ❌ Error importando jarvis: {e}")
            errors.append("Verifica que todas las dependencias estén instaladas")

    # Check orchestrator
    try:
        from jarvis.orchestrator import JarvisOrchestrator
        print("  ✅ jarvis.orchestrator importa correctamente")
    except ImportError as e:
        print(f"  ❌ Error importando jarvis.orchestrator: {e}")
        errors.append("Verifica que todas las dependencias estén instaladas")

    # Summary
    print("\n" + "="*60)
    if errors:
        print("❌ INSTALACIÓN INCOMPLETA")
        print("\nEjecuta estos comandos:\n")
        for cmd in errors:
            print(f"  {cmd}")
        sys.exit(1)
    elif warnings:
        print("⚠️  INSTALACIÓN PARCIAL")
        print("\nAdvertencias:")
        for warning in warnings:
            print(f"  - {warning}")
        print("\nPuedes continuar, pero algunas funciones pueden no estar disponibles.")
        sys.exit(0)
    else:
        print("✅ INSTALACIÓN COMPLETA")
        print("\nJARVIS está listo para usar. Ejecuta:")
        print("  python app_desktop_full.py")
        print("  python jarvis_cli.py")
        sys.exit(0)

if __name__ == "__main__":
    main()
