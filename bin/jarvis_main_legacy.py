#!/usr/bin/env python3
"""Jarvis - Main Entry Point."""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from jarvis import JarvisConfig, JarvisOrchestrator
from jarvis.ui import Console


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Jarvis - Local AI Assistant with Voice, RAG, and System Automation"
    )

    parser.add_argument(
        "--mode",
        choices=["voice", "text", "cli"],
        default="text",
        help="Interaction mode (default: text)"
    )

    parser.add_argument(
        "--query",
        type=str,
        help="Single query to process (text mode only)"
    )

    parser.add_argument(
        "--no-voice-output",
        action="store_true",
        help="Disable voice output"
    )

    parser.add_argument(
        "--no-rag",
        action="store_true",
        help="Disable RAG"
    )

    parser.add_argument(
        "--llm-provider",
        choices=["ollama", "openai", "anthropic"],
        default="ollama",
        help="LLM provider (default: ollama)"
    )

    parser.add_argument(
        "--llm-model",
        type=str,
        default="llama3.2:3b",
        help="LLM model (default: llama3.2:3b)"
    )

    parser.add_argument(
        "--wake-word",
        type=str,
        default="jarvis",
        help="Wake word for voice mode (default: jarvis)"
    )

    args = parser.parse_args()

    # Create config
    config = JarvisConfig()
    config.tts_enabled = not args.no_voice_output
    config.rag_enabled = not args.no_rag
    config.llm_provider = args.llm_provider
    config.llm_model = args.llm_model
    config.wake_word = args.wake_word

    # Initialize Jarvis
    # Use simple prints for init (before Console is created)
    print("Iniciando Jarvis...")
    jarvis = JarvisOrchestrator(config)
    print("Jarvis listo\n")

    # Run appropriate mode
    if args.mode == "voice":
        print(f"🎤 Modo voz activado (wake word: '{args.wake_word}')")
        print("Presiona Ctrl+C para salir\n")
        jarvis.listen_and_respond()

    elif args.mode == "text":
        # Initialize professional console UI
        console = Console(use_colors=True)

        if args.query:
            # Single query
            console.print_user_input(args.query)
            console.print_processing()
            response = jarvis.process_query(args.query, use_voice=config.tts_enabled)

            # Handle interactive responses
            if response.get("requires_user_choice"):
                question = response.get("answer", "¿Que quieres hacer?")
                options = response.get("options", [])
                console.print_options(question, options)

                # Get user choice
                choice_input = input().strip()
                if choice_input.isdigit():
                    choice_response = jarvis.handle_user_choice(choice_input)
                    console.print_response(choice_response.get("answer", "Sin respuesta"))
                else:
                    console.print_warning("Opcion no valida. Cancelado.")
            else:
                if response.get("success"):
                    console.print_response(response['answer'])
                else:
                    console.print_error(response['answer'])
        else:
            # Interactive text mode
            console.print_banner()
            console.print_info("Escribe 'salir' o 'exit' para terminar")

            while True:
                try:
                    query = console.prompt("Tu: ")
                    if not query:
                        continue

                    if query.lower() in ['salir', 'exit', 'quit']:
                        console.print_info("Hasta luego!")
                        break

                    console.print_processing()
                    response = jarvis.process_query(query, use_voice=config.tts_enabled)

                    # Handle interactive responses (multiple choice)
                    if response.get("requires_user_choice"):
                        question = response.get("answer", "¿Que quieres hacer?")
                        options = response.get("options", [])
                        console.print_options(question, options)

                        # Get user choice
                        choice_input = input().strip()
                        if choice_input.isdigit():
                            choice_response = jarvis.handle_user_choice(choice_input)
                            console.print_response(choice_response.get("answer", "Sin respuesta"))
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

    elif args.mode == "cli":
        # Import CLI
        from jarvis_cli import JarvisCLI
        cli = JarvisCLI(jarvis)
        cli.run()


if __name__ == "__main__":
    main()
