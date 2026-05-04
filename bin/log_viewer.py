#!/usr/bin/env python
"""
Log Viewer - Consola de logs en tiempo real para JARVIS
Muestra logs con colores y permite filtrar por nivel/módulo
"""
import sys
import time
import os
from pathlib import Path
from datetime import datetime
import argparse

# ANSI color codes
COLORS = {
    'DEBUG': '\033[36m',     # Cyan
    'INFO': '\033[32m',      # Green
    'WARNING': '\033[33m',   # Yellow
    'ERROR': '\033[31m',     # Red
    'CRITICAL': '\033[35m',  # Magenta
    'RESET': '\033[0m',      # Reset
    'BOLD': '\033[1m',       # Bold
    'DIM': '\033[2m',        # Dim
}

def clear_screen():
    """Clear terminal screen."""
    os.system('cls' if os.name == 'nt' else 'clear')

def colorize(text: str, level: str) -> str:
    """Add color to log level."""
    color = COLORS.get(level, COLORS['RESET'])
    return f"{color}{level}{COLORS['RESET']}"

def parse_log_line(line: str) -> dict:
    """Parse log line into components."""
    # Format: 2026-05-02 10:14:06,238 | INFO | efficient_rag | Message
    parts = line.split('|', 3)
    if len(parts) < 4:
        return None

    try:
        timestamp = parts[0].strip()
        level = parts[1].strip()
        module = parts[2].strip()
        message = parts[3].strip()

        return {
            'timestamp': timestamp,
            'level': level,
            'module': module,
            'message': message,
            'raw': line
        }
    except Exception:
        return None

def format_log_entry(entry: dict, show_timestamp: bool = True, show_module: bool = True) -> str:
    """Format log entry with colors."""
    if not entry:
        return ""

    parts = []

    # Timestamp
    if show_timestamp:
        # Show only time (HH:MM:SS) for compactness
        try:
            dt = datetime.strptime(entry['timestamp'], '%Y-%m-%d %H:%M:%S,%f')
            time_str = dt.strftime('%H:%M:%S')
            parts.append(f"{COLORS['DIM']}{time_str}{COLORS['RESET']}")
        except Exception:
            parts.append(f"{COLORS['DIM']}{entry['timestamp']}{COLORS['RESET']}")

    # Level (colored)
    parts.append(f"[{colorize(entry['level'], entry['level'])}]")

    # Module
    if show_module:
        module_short = entry['module'].split('.')[-1]  # Show only last part
        parts.append(f"{COLORS['BOLD']}{module_short}{COLORS['RESET']}")

    # Message
    parts.append(entry['message'])

    return " ".join(parts)

def tail_file(file_path: Path, n: int = 20):
    """Get last N lines from file."""
    if not file_path.exists():
        return []

    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
        lines = f.readlines()
        return lines[-n:] if len(lines) > n else lines

def follow_file(file_path: Path, level_filter: str = None, module_filter: str = None,
                show_timestamp: bool = True, show_module: bool = True, initial_lines: int = 20):
    """Follow log file in real-time (like tail -f)."""

    # Print header
    print(f"\n{COLORS['BOLD']}{'='*80}{COLORS['RESET']}")
    print(f"{COLORS['BOLD']}📊 JARVIS LOG VIEWER - Tiempo Real{COLORS['RESET']}")
    print(f"{COLORS['DIM']}Archivo: {file_path}{COLORS['RESET']}")
    if level_filter:
        print(f"{COLORS['DIM']}Filtro nivel: {level_filter}{COLORS['RESET']}")
    if module_filter:
        print(f"{COLORS['DIM']}Filtro módulo: {module_filter}{COLORS['RESET']}")
    print(f"{COLORS['BOLD']}{'='*80}{COLORS['RESET']}\n")

    # Show last N lines
    if initial_lines > 0:
        print(f"{COLORS['DIM']}--- Últimas {initial_lines} líneas ---{COLORS['RESET']}")
        for line in tail_file(file_path, initial_lines):
            entry = parse_log_line(line.strip())
            if entry:
                # Apply filters
                if level_filter and entry['level'] != level_filter:
                    continue
                if module_filter and module_filter.lower() not in entry['module'].lower():
                    continue

                print(format_log_entry(entry, show_timestamp, show_module))
        print(f"{COLORS['DIM']}--- Nuevos logs ---{COLORS['RESET']}\n")

    # Follow new lines
    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
        # Go to end of file
        f.seek(0, 2)

        while True:
            line = f.readline()

            if not line:
                time.sleep(0.1)  # Wait for new lines
                continue

            entry = parse_log_line(line.strip())
            if entry:
                # Apply filters
                if level_filter and entry['level'] != level_filter:
                    continue
                if module_filter and module_filter.lower() not in entry['module'].lower():
                    continue

                print(format_log_entry(entry, show_timestamp, show_module))
                sys.stdout.flush()

def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description='Consola de logs en tiempo real para JARVIS',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos:
  python bin/log_viewer.py                          # Ver todos los logs
  python bin/log_viewer.py --level ERROR            # Solo errores
  python bin/log_viewer.py --module orchestrator    # Solo orchestrator
  python bin/log_viewer.py --file daemon            # Ver logs del daemon
  python bin/log_viewer.py --no-timestamp           # Sin timestamps
        """
    )

    parser.add_argument(
        '--file', '-f',
        choices=['jarvis', 'daemon', 'watchdog', 'rag'],
        default='jarvis',
        help='Archivo de log a seguir (default: jarvis)'
    )

    parser.add_argument(
        '--level', '-l',
        choices=['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'],
        help='Filtrar por nivel de log'
    )

    parser.add_argument(
        '--module', '-m',
        help='Filtrar por módulo (ej: orchestrator, smart_launcher)'
    )

    parser.add_argument(
        '--no-timestamp', '-nt',
        action='store_true',
        help='Ocultar timestamps'
    )

    parser.add_argument(
        '--no-module', '-nm',
        action='store_true',
        help='Ocultar nombres de módulo'
    )

    parser.add_argument(
        '--lines', '-n',
        type=int,
        default=20,
        help='Número de líneas iniciales a mostrar (default: 20)'
    )

    args = parser.parse_args()

    # Determine log file path
    project_root = Path(__file__).parent.parent
    log_files = {
        'jarvis': project_root / 'logs' / 'jarvis.log',
        'daemon': project_root / 'logs' / 'jarvis_daemon_voice.log',  # Voice daemon específico
        'watchdog': project_root / 'logs' / 'jarvis_daemon.log',      # Watchdog
        'rag': project_root / 'logs' / 'rag.log',
    }

    log_file = log_files[args.file]

    if not log_file.exists():
        print(f"{COLORS['ERROR']}❌ ERROR: Archivo de log no encontrado: {log_file}{COLORS['RESET']}")
        print(f"{COLORS['DIM']}Asegúrate de que JARVIS esté corriendo.{COLORS['RESET']}")
        sys.exit(1)

    try:
        follow_file(
            log_file,
            level_filter=args.level,
            module_filter=args.module,
            show_timestamp=not args.no_timestamp,
            show_module=not args.no_module,
            initial_lines=args.lines
        )
    except KeyboardInterrupt:
        print(f"\n\n{COLORS['DIM']}Log viewer cerrado.{COLORS['RESET']}")
        sys.exit(0)

if __name__ == '__main__':
    main()
