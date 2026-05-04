#!/usr/bin/env python3
"""JARVIS - Quick Launch Script with Professional UI."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from jarvis import JarvisConfig, JarvisOrchestrator
from jarvis.ui import Console


def main():
    """Launch JARVIS with professional UI."""
    # Initialize console
    console = Console(use_colors=True)
    console.print_banner()

    # Initialize JARVIS
    console.print_processing("Inicializando JARVIS...")
    try:
        config = JarvisConfig()
        jarvis = JarvisOrchestrator(config)
        console.print_success("JARVIS listo!")
    except Exception as e:
        console.print_error(f"Error al inicializar: {e}")
        return 1

    # Quick stats
    stats = jarvis.get_stats()
    print(f"  {console._apply_color('>', Colors.TEXT_DIM if hasattr(console, 'Colors') else '')} Herramientas: {stats['tools']['total_tools']}")
    print(f"  {console._apply_color('>', Colors.TEXT_DIM if hasattr(console, 'Colors') else '')} RAG: {'Disponible' if stats['rag']['available'] else 'No disponible'}")
    print()

    # Main loop
    while True:
        try:
            query = console.prompt()
            if not query:
                continue

            if query.lower() in ['salir', 'exit', 'quit', '/exit', '/quit']:
                console.print_info("Hasta luego!")
                break

            # Special commands
            if query == '/help':
                console.print_help()
                continue
            elif query == '/stats':
                console.print_statistics(stats)
                continue

            # Process query
            console.print_processing()
            response = jarvis.process_query(query)

            # Handle interactive responses (multiple choice)
            if response.get("requires_user_choice"):
                question = response.get("answer", "¿Que quieres hacer?")
                options = response.get("options", [])
                console.print_options(question, options)

                # Get user choice
                choice_input = input().strip()
                if choice_input.isdigit():
                    choice_response = jarvis.handle_user_choice(choice_input)
                    if choice_response.get("success"):
                        console.print_response(choice_response.get("answer", "Sin respuesta"))
                    else:
                        console.print_error(choice_response.get("answer", "Error"))
                else:
                    console.print_warning("Opcion no valida. Cancelado.")
            else:
                # Regular response
                if response.get("success"):
                    console.print_response(response['answer'])
                else:
                    console.print_error(response['answer'])

        except KeyboardInterrupt:
            console.print_info("\nHasta luego!")
            break
        except Exception as e:
            console.print_error(f"Error: {e}")

    return 0


if __name__ == "__main__":
    # Import Colors for stats display
    from jarvis.ui.console import Colors
    sys.exit(main())
