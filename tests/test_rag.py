#!/usr/bin/env python3
"""Simple test script for RAG system - avoids terminal encoding issues."""
import sys

# Set UTF-8 encoding for Windows
if sys.platform == "win32":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

import pytest

try:
    from rag_pipeline import RAGPipeline
except ImportError as _e:
    pytest.skip(f"Legacy RAG pipeline deps not available: {_e}", allow_module_level=True)


def print_separator(title=""):
    print("\n" + "="*70)
    if title:
        print(f"  {title}")
        print("="*70)

# Initialize pipeline
print_separator("EJEMPLO 1: Ver Estadísticas")
pipeline = RAGPipeline()
stats = pipeline.stats()

print(f"Total chunks: {stats['total_chunks']}")
print(f"Total tokens: {stats['total_tokens']}")
print(f"Dimensión embeddings: {stats['dimension']}")

# Test 2: Inspect (retrieve without LLM)
print_separator("EJEMPLO 2: Inspect Mode (SIN llamar al LLM)")
print("\nPregunta: What is multi-factor authentication?\n")

query_embedding = pipeline.embedder.embed("What is multi-factor authentication?")
retrieved = pipeline.vector_store.search(query_embedding, k=5)

if retrieved:
    for i, (chunk, distance) in enumerate(retrieved, 1):
        print(f"\n--- Chunk {i} | Distance: {distance:.4f} | Tokens: {chunk['tokens']} ---")
        print(f"Source: {chunk['metadata'].get('filename', 'Unknown')}")
        print("\nContent preview (first 300 chars):")
        print(chunk['content'][:300] + "..." if len(chunk['content']) > 300 else chunk['content'])
else:
    print("No chunks found")

# Test 3: Check Ollama availability
print_separator("EJEMPLO 3: Verificar Ollama")
try:
    import requests
    response = requests.get("http://localhost:11434/api/tags", timeout=2)
    if response.status_code == 200:
        models = response.json().get('models', [])
        print("Ollama está corriendo!")
        print(f"Modelos disponibles: {len(models)}")
        for model in models[:3]:  # Show first 3
            print(f"  - {model['name']}")

        # Test query with Ollama
        print_separator("EJEMPLO 4: Query con Ollama (si está disponible)")

        # Use first available model
        if models:
            model_name = models[0]['name']
            print(f"\nUsando modelo: {model_name}")
            print("Pregunta: What is the CIA triad?")

            result = pipeline.query(
                "What is the CIA triad?",
                top_k=3,
                context_budget=800,  # Smaller budget for demo
                max_response_tokens=200,
                debug=False
            )

            print("\nRespuesta:")
            print(result['answer'])
            print("\n--- Métricas ---")
            print(f"Chunks recuperados: {result['chunks_retrieved']}")
            print(f"Chunks usados: {result['chunks_used']}")
            print(f"Tokens de contexto: {result['tokens_context']}")
            print(f"Tokens totales: {result['tokens_total']}")
            print(f"Latencia: {result['latency_ms']:.2f}ms")
            print(f"Cacheado: {result['cached']}")
        else:
            print("No hay modelos instalados en Ollama")

    else:
        print("Ollama no responde correctamente")
        print("Para usar Ollama:")
        print("  1. Instalar: https://ollama.ai")
        print("  2. Correr: ollama serve")
        print("  3. Descargar modelo: ollama pull llama3.2:3b")

except requests.exceptions.ConnectionError:
    print("Ollama NO está corriendo")
    print("\nPara probarlo con Ollama:")
    print("  1. Instalar Ollama: https://ollama.ai")
    print("  2. Ejecutar: ollama serve")
    print("  3. Descargar un modelo: ollama pull llama3.2:3b")
    print("  4. Volver a ejecutar este script")
except Exception as e:
    print(f"Error verificando Ollama: {e}")

# Test 4: Context optimization demo
print_separator("EJEMPLO 5: Optimización de Contexto")
print("\nPregunta: Explain IDS vs IPS")

query_emb = pipeline.embedder.embed("Explain IDS vs IPS")
retrieved = pipeline.vector_store.search(query_emb, k=5)

print(f"\nChunks recuperados: {len(retrieved)}")
total_tokens_raw = sum(chunk['tokens'] for chunk, _ in retrieved)
print(f"Tokens totales (sin optimizar): {total_tokens_raw}")

# Optimize
context, stats = pipeline.optimizer.optimize(retrieved, max_tokens=500, deduplicate=True)

print("\nDespués de optimización:")
print(f"  Chunks usados: {stats['chunks_used']}")
print(f"  Chunks eliminados (duplicados): {stats['chunks_dropped']}")
print(f"  Tokens usados: {stats['tokens_used']}")
print(f"  Ahorro: {total_tokens_raw - stats['tokens_used']} tokens ({100*(total_tokens_raw - stats['tokens_used'])/total_tokens_raw:.1f}%)")

print("\nContexto optimizado (primeros 500 caracteres):")
print(context[:500] + "...")

print_separator("FIN DE LAS PRUEBAS")
print("\nPróximos pasos:")
print("  1. Si Ollama funciona, prueba queries reales")
print("  2. Si no, instala Ollama o usa OpenAI/Anthropic con API key")
print("  3. Revisa los logs en: logs/rag.log")
print("  4. Revisa las métricas en: logs/metrics.jsonl")
