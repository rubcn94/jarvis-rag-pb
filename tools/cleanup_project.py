#!/usr/bin/env python3
"""
Script de limpieza automatizada del proyecto RAG
Mueve archivos obsoletos a _TO_DELETE/ para revisión manual
Genera reporte detallado de limpieza
"""

import os
import shutil
from pathlib import Path
from datetime import datetime

# Rutas
PROJECT_ROOT = Path(__file__).parent
TO_DELETE_DIR = PROJECT_ROOT / "_TO_DELETE"
REPORT_FILE = PROJECT_ROOT / "cleanup_report.txt"

# Archivos a eliminar (tests experimentales en raíz)
FILES_TO_REMOVE = [
    "test_smart_launch_choices.py",
    "test_smart_launcher_ui.py",
    "test_ui_styles.py",
    "test_rasa_nlu.py",
    "test_search_ui.py",
    "test_new_ui.py",
    "test_oauth_buttons.py",
    "ui_choice_dialog.py",
    "ui_dialogs.py",
    "ui_styles_improved.py",
]

# Scripts .bat redundantes
BAT_FILES_TO_REMOVE = [
    "jarvis.bat",
    "quick_launch.bat",
    "test_oauth_wizard.bat",
]

# Carpetas de backup
FOLDERS_TO_REMOVE = [
    "_backup_final",
    "_backup_limpieza",
    "archive",
]

# Dependencias a eliminar de requirements.txt
DEPS_TO_REMOVE = [
    "FlagEmbedding>=1.2.0",
    "qdrant-client>=1.12.0",
    "langgraph>=1.1.0",
    "langgraph-checkpoint-sqlite>=3.0.0",
    "aiosqlite>=0.19.0",
    "faster-whisper>=1.0.0",
    "groq>=0.9.0",
    "rasa>=3.6.0",
]


def create_to_delete_dir():
    """Crea carpeta temporal para archivos a eliminar"""
    TO_DELETE_DIR.mkdir(exist_ok=True)
    print(f"[OK] Carpeta creada: {TO_DELETE_DIR}")


def move_files():
    """Mueve archivos obsoletos a _TO_DELETE/"""
    moved = []
    not_found = []

    for filename in FILES_TO_REMOVE + BAT_FILES_TO_REMOVE:
        src = PROJECT_ROOT / filename
        dst = TO_DELETE_DIR / filename

        if src.exists():
            shutil.move(str(src), str(dst))
            moved.append(filename)
            print(f"  [+] Movido: {filename}")
        else:
            not_found.append(filename)

    return moved, not_found


def move_folders():
    """Mueve carpetas de backup a _TO_DELETE/"""
    moved = []
    not_found = []

    for foldername in FOLDERS_TO_REMOVE:
        src = PROJECT_ROOT / foldername
        dst = TO_DELETE_DIR / foldername

        if src.exists() and src.is_dir():
            shutil.move(str(src), str(dst))
            moved.append(foldername)
            print(f"  [+] Movida carpeta: {foldername}")
        else:
            not_found.append(foldername)

    return moved, not_found


def clean_requirements():
    """Elimina dependencias no usadas de requirements.txt"""
    req_file = PROJECT_ROOT / "requirements.txt"

    if not req_file.exists():
        print("[!] requirements.txt no encontrado")
        return [], []

    with open(req_file, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    original_count = len([l for l in lines if l.strip() and not l.strip().startswith('#')])

    # Filtrar dependencias
    new_lines = []
    removed = []

    for line in lines:
        stripped = line.strip()

        # Mantener comentarios y líneas vacías
        if not stripped or stripped.startswith('#'):
            new_lines.append(line)
            continue

        # Buscar si es una dependencia a eliminar
        should_remove = False
        for dep in DEPS_TO_REMOVE:
            dep_name = dep.split('>=')[0].split('==')[0].lower()
            line_dep = stripped.split('>=')[0].split('==')[0].lower()

            if dep_name == line_dep:
                should_remove = True
                removed.append(stripped)
                break

        if not should_remove:
            new_lines.append(line)

    # Escribir nuevo requirements.txt
    with open(req_file, 'w', encoding='utf-8') as f:
        f.writelines(new_lines)

    new_count = len([l for l in new_lines if l.strip() and not l.strip().startswith('#')])

    return removed, (original_count, new_count)


def calculate_space_saved():
    """Calcula espacio recuperado"""
    total_size = 0

    if TO_DELETE_DIR.exists():
        for root, dirs, files in os.walk(TO_DELETE_DIR):
            for file in files:
                filepath = Path(root) / file
                total_size += filepath.stat().st_size

    return total_size


def generate_report(moved_files, moved_folders, removed_deps, deps_count, not_found_files, not_found_folders):
    """Genera reporte de limpieza"""
    space_saved = calculate_space_saved()

    report = f"""
{'='*70}
REPORTE DE LIMPIEZA DEL PROYECTO RAG
{'='*70}
Fecha: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

{'='*70}
1. ARCHIVOS MOVIDOS A _TO_DELETE/
{'='*70}

Archivos Python/BAT (total: {len(moved_files)}):
"""

    for f in moved_files:
        report += f"  [OK] {f}\n"

    report += f"""
{'='*70}
2. CARPETAS MOVIDAS A _TO_DELETE/
{'='*70}

Total carpetas: {len(moved_folders)}
"""

    for f in moved_folders:
        report += f"  [OK] {f}/\n"

    report += f"""
{'='*70}
3. DEPENDENCIAS ELIMINADAS DE requirements.txt
{'='*70}

Dependencias antes: {deps_count[0]}
Dependencias después: {deps_count[1]}
Eliminadas: {len(removed_deps)}

"""

    for dep in removed_deps:
        report += f"  [X] {dep}\n"

    if not_found_files or not_found_folders:
        report += f"""
{'='*70}
4. ARCHIVOS NO ENCONTRADOS (ya eliminados previamente)
{'='*70}
"""
        for f in not_found_files + not_found_folders:
            report += f"  [!] {f}\n"

    report += f"""
{'='*70}
5. ESPACIO RECUPERADO
{'='*70}

Total: {space_saved / 1024:.2f} KB ({space_saved} bytes)

{'='*70}
6. PRÓXIMOS PASOS
{'='*70}

1. Revisa los archivos en _TO_DELETE/ para confirmar que no son necesarios
2. Si todo está OK, elimina la carpeta _TO_DELETE/ manualmente:

   rmdir /s /q _TO_DELETE

3. Reinstala dependencias actualizadas:

   pip install -r requirements.txt --upgrade

4. Haz commit de los cambios:

   git add -A
   git commit -m "Limpieza: eliminados archivos obsoletos y dependencias no usadas"

{'='*70}
"""

    # Escribir reporte
    with open(REPORT_FILE, 'w', encoding='utf-8') as f:
        f.write(report)

    print(report)
    print(f"\n[*] Reporte guardado en: {REPORT_FILE}")


def main():
    print("\n[*] INICIANDO LIMPIEZA DEL PROYECTO RAG\n")

    # 1. Crear carpeta temporal
    create_to_delete_dir()

    # 2. Mover archivos
    print("\n[*] Moviendo archivos obsoletos...")
    moved_files, not_found_files = move_files()

    # 3. Mover carpetas
    print("\n[*] Moviendo carpetas de backup...")
    moved_folders, not_found_folders = move_folders()

    # 4. Limpiar requirements.txt
    print("\n[*] Limpiando requirements.txt...")
    removed_deps, deps_count = clean_requirements()
    print(f"  [OK] Eliminadas {len(removed_deps)} dependencias")

    # 5. Generar reporte
    print("\n[*] Generando reporte...")
    generate_report(moved_files, moved_folders, removed_deps, deps_count, not_found_files, not_found_folders)

    print("\n[OK] LIMPIEZA COMPLETADA\n")
    print(f"[!] IMPORTANTE: Revisa _TO_DELETE/ antes de eliminar definitivamente\n")


if __name__ == "__main__":
    main()
