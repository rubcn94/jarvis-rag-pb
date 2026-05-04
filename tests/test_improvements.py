#!/usr/bin/env python3
"""Testing script para verificar mejoras Phase 1."""
import io
import sys

# Fix para Windows encoding
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

import time

import pytest

try:
    from rag_pipeline import RAGPipeline
except ImportError as _e:
    pytest.skip(f"Legacy RAG pipeline deps not available: {_e}", allow_module_level=True)

# Inicializar pipeline
print("🔄 Inicializando pipeline...")
pipeline = RAGPipeline()
stats = pipeline.stats()
print(f"✅ Base de datos: {stats['total_chunks']:,} chunks, {stats['total_tokens']:,} tokens\n")

# Queries de test útiles para Security+
test_queries = [
    {
        "query": "¿Qué es el CIA triad?",
        "description": "Concepto fundamental de seguridad",
        "threshold": 0.7
    },
    {
        "query": "Diferencia entre IDS e IPS",
        "description": "Comparación de tecnologías",
        "threshold": 0.7
    },
    {
        "query": "¿Qué es MFA y por qué es importante?",
        "description": "Autenticación multi-factor",
        "threshold": 0.7
    },
    {
        "query": "Tipos de malware más comunes",
        "description": "Amenazas de seguridad",
        "threshold": 0.7
    },
    {
        "query": "¿Qué es un SIEM?",
        "description": "Herramienta de monitoreo",
        "threshold": 0.7
    },
    {
        "query": "cualquier cosa sin sentido",
        "description": "Test de threshold - debe filtrar",
        "threshold": 0.7
    }
]

print("=" * 80)
print("TESTING - BÚSQUEDA SEMÁNTICA CON COSINE SIMILARITY")
print("=" * 80)

for i, test in enumerate(test_queries, 1):
    print(f"\n{'='*80}")
    print(f"TEST {i}/{len(test_queries)}: {test['description']}")
    print(f"Query: \"{test['query']}\"")
    print(f"Threshold: {test['threshold']}")
    print(f"{'='*80}")

    # Búsqueda sin LLM (solo embeddings)
    start = time.time()
    query_emb = pipeline.embedder.embed(test['query'])
    retrieved = pipeline.vector_store.search(query_emb, k=5, threshold=test['threshold'])
    elapsed = (time.time() - start) * 1000

    print(f"\n⏱️  Latencia: {elapsed:.0f}ms")
    print(f"📊 Resultados: {len(retrieved)} chunks con similitud >= {test['threshold']}")

    if not retrieved:
        print(f"\n⚠️  NO HAY RESULTADOS - El threshold {test['threshold']} es muy estricto o no hay info relevante")
    else:
        print(f"\n{'─'*80}")
        print("TOP RESULTADOS:")
        print(f"{'─'*80}")
        for j, (chunk, score) in enumerate(retrieved[:3], 1):
            filename = chunk['metadata'].get('filename', 'Unknown')
            tokens = chunk['tokens']
            content_preview = chunk['content'][:200].replace('\n', ' ')

            # Indicador de relevancia
            if score > 0.9:
                indicator = "🟢 EXCELENTE"
            elif score > 0.8:
                indicator = "🟡 BUENO"
            elif score > 0.7:
                indicator = "🟠 ACEPTABLE"
            else:
                indicator = "🔴 BAJO"

            print(f"\n{j}. {indicator} | Score: {score:.4f}")
            print(f"   📄 {filename} ({tokens} tokens)")
            print(f"   💬 {content_preview}...")

    # Pequeña pausa entre queries
    time.sleep(0.5)

# Test comparativo con diferentes thresholds
print(f"\n\n{'='*80}")
print("TEST COMPARATIVO - DIFERENTES THRESHOLDS")
print(f"{'='*80}")

comparative_query = "¿Qué es encryption?"
thresholds = [0.5, 0.6, 0.7, 0.8, 0.9]

print(f"\nQuery: \"{comparative_query}\"")
query_emb = pipeline.embedder.embed(comparative_query)

print(f"\n{'Threshold':<12} | {'Resultados':<12} | {'Top Score':<12}")
print("─" * 45)

for thresh in thresholds:
    retrieved = pipeline.vector_store.search(query_emb, k=10, threshold=thresh)
    top_score = retrieved[0][1] if retrieved else 0.0
    print(f"{thresh:<12.2f} | {len(retrieved):<12} | {top_score:<12.4f}")

# Análisis de distribución de scores
print(f"\n\n{'='*80}")
print("ANÁLISIS DE DISTRIBUCIÓN DE SCORES")
print(f"{'='*80}")

analysis_query = "port security attack mitigation"
print(f"\nQuery: \"{analysis_query}\"")
query_emb = pipeline.embedder.embed(analysis_query)
retrieved = pipeline.vector_store.search(query_emb, k=20, threshold=0.0)  # Sin threshold

if retrieved:
    scores = [score for _, score in retrieved]
    print(f"\nTotal chunks recuperados (top 20): {len(retrieved)}")
    print(f"Score máximo: {max(scores):.4f}")
    print(f"Score mínimo: {min(scores):.4f}")
    print(f"Score promedio: {sum(scores)/len(scores):.4f}")

    # Distribución por rangos
    ranges = {
        "🟢 Excelente (>0.9)": sum(1 for s in scores if s > 0.9),
        "🟡 Bueno (0.8-0.9)": sum(1 for s in scores if 0.8 < s <= 0.9),
        "🟠 Aceptable (0.7-0.8)": sum(1 for s in scores if 0.7 < s <= 0.8),
        "🔴 Bajo (0.6-0.7)": sum(1 for s in scores if 0.6 < s <= 0.7),
        "⚫ Muy bajo (<0.6)": sum(1 for s in scores if s <= 0.6)
    }

    print("\nDistribución de scores:")
    for range_name, count in ranges.items():
        bar = "█" * count
        print(f"{range_name:<25} | {count:>2} | {bar}")

print(f"\n\n{'='*80}")
print("✅ TESTING COMPLETADO")
print(f"{'='*80}")
print("\n💡 RECOMENDACIONES:")
print("   - Threshold 0.7 es un buen balance para queries generales")
print("   - Threshold 0.8+ para búsquedas muy específicas")
print("   - Threshold 0.5-0.6 para exploratory queries")
print("\n🔍 Abre http://127.0.0.1:7860 para probar interactivamente")
