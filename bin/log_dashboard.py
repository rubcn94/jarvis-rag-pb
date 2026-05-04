#!/usr/bin/env python
"""
Log Dashboard - Panel de logs con múltiples ventanas
Muestra JARVIS + Voice Daemon + RAG simultáneamente
"""
import sys
import time
import os
from pathlib import Path
from datetime import datetime
from threading import Thread
from collections import deque

# ANSI color codes
COLORS = {
    'DEBUG': '\033[36m',
    'INFO': '\033[32m',
    'WARNING': '\033[33m',
    'ERROR': '\033[31m',
    'CRITICAL': '\033[35m',
    'RESET': '\033[0m',
    'BOLD': '\033[1m',
    'DIM': '\033[2m',
    'CLEAR': '\033[2J\033[H',  # Clear screen and move to top
}

# Log buffers (one per file)
log_buffers = {
    'jarvis': deque(maxlen=10),
    'daemon': deque(maxlen=10),
    'rag': deque(maxlen=5),
}

def parse_log_line(line: str) -> dict:
    """Parse log line."""
    parts = line.split('|', 3)
    if len(parts) < 4:
        return None

    try:
        timestamp = parts[0].strip()
        level = parts[1].strip()
        module = parts[2].strip()
        message = parts[3].strip()

        # Extract time only
        dt = datetime.strptime(timestamp, '%Y-%m-%d %H:%M:%S,%f')
        time_str = dt.strftime('%H:%M:%S')

        return {
            'time': time_str,
            'level': level,
            'module': module.split('.')[-1],
            'message': message[:60],  # Truncate long messages
        }
    except Exception:
        return None

def colorize_level(level: str) -> str:
    """Colorize log level."""
    color = COLORS.get(level, COLORS['RESET'])
    return f"{color}{level:8}{COLORS['RESET']}"

def tail_and_follow(file_path: Path, buffer_name: str):
    """Tail file and add to buffer."""
    if not file_path.exists():
        return

    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
        # Start at end
        f.seek(0, 2)

        while True:
            line = f.readline()
            if not line:
                time.sleep(0.1)
                continue

            entry = parse_log_line(line.strip())
            if entry:
                log_buffers[buffer_name].append(entry)

def render_dashboard():
    """Render dashboard to terminal."""
    while True:
        # Clear screen
        print(COLORS['CLEAR'], end='')

        # Header
        print(f"{COLORS['BOLD']}{'='*120}{COLORS['RESET']}")
        print(f"{COLORS['BOLD']}📊 JARVIS LOG DASHBOARD - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}{COLORS['RESET']}")
        print(f"{COLORS['BOLD']}{'='*120}{COLORS['RESET']}\n")

        # Panel 1: JARVIS Main
        print(f"{COLORS['BOLD']}🟢 JARVIS Main Logs{COLORS['RESET']} (últimas 10)")
        print(f"{COLORS['DIM']}{'─'*120}{COLORS['RESET']}")
        for entry in log_buffers['jarvis']:
            print(f"{COLORS['DIM']}{entry['time']}{COLORS['RESET']} "
                  f"{colorize_level(entry['level'])} "
                  f"{COLORS['BOLD']}{entry['module']:15}{COLORS['RESET']} "
                  f"{entry['message']}")
        print()

        # Panel 2: Voice Daemon
        print(f"{COLORS['BOLD']}🎤 Voice Daemon Logs{COLORS['RESET']} (últimas 10)")
        print(f"{COLORS['DIM']}{'─'*120}{COLORS['RESET']}")
        for entry in log_buffers['daemon']:
            print(f"{COLORS['DIM']}{entry['time']}{COLORS['RESET']} "
                  f"{colorize_level(entry['level'])} "
                  f"{COLORS['BOLD']}{entry['module']:15}{COLORS['RESET']} "
                  f"{entry['message']}")
        print()

        # Panel 3: RAG
        print(f"{COLORS['BOLD']}📚 RAG System Logs{COLORS['RESET']} (últimas 5)")
        print(f"{COLORS['DIM']}{'─'*120}{COLORS['RESET']}")
        for entry in log_buffers['rag']:
            print(f"{COLORS['DIM']}{entry['time']}{COLORS['RESET']} "
                  f"{colorize_level(entry['level'])} "
                  f"{COLORS['BOLD']}{entry['module']:15}{COLORS['RESET']} "
                  f"{entry['message']}")
        print()

        # Footer
        print(f"{COLORS['DIM']}{'─'*120}{COLORS['RESET']}")
        print(f"{COLORS['DIM']}Presiona Ctrl+C para salir{COLORS['RESET']}")

        # Refresh every second
        time.sleep(1)

def main():
    """Main entry point."""
    project_root = Path(__file__).parent.parent
    log_files = {
        'jarvis': project_root / 'logs' / 'jarvis.log',
        'daemon': project_root / 'logs' / 'jarvis_daemon_voice.log',  # Voice daemon específico
        'rag': project_root / 'logs' / 'rag.log',
    }

    # Check if any log file exists
    if not any(f.exists() for f in log_files.values()):
        print(f"{COLORS['ERROR']}❌ No se encontraron archivos de log{COLORS['RESET']}")
        print(f"{COLORS['DIM']}Asegúrate de que JARVIS esté corriendo.{COLORS['RESET']}")
        sys.exit(1)

    # Start tail threads
    threads = []
    for name, path in log_files.items():
        if path.exists():
            t = Thread(target=tail_and_follow, args=(path, name), daemon=True)
            t.start()
            threads.append(t)

    # Wait a bit for initial data
    time.sleep(0.5)

    # Render dashboard
    try:
        render_dashboard()
    except KeyboardInterrupt:
        print(f"\n\n{COLORS['DIM']}Dashboard cerrado.{COLORS['RESET']}")
        sys.exit(0)

if __name__ == '__main__':
    main()
