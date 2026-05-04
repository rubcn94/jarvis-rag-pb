# Elasticsearch Advanced Features - Pending Implementation

## Estado: 📋 PENDIENTE (implementar después de validar OAuth)

---

## Resumen

Integrar funcionalidades avanzadas de Elasticsearch para mejorar la búsqueda local y LLM en JARVIS:

1. **Proximity Searches** (búsquedas por proximidad)
2. **Fuzzy Search** (tolerancia a errores tipográficos)
3. **Synonyms** (sinónimos)
4. **Highlighting** (resaltado de coincidencias)

---

## 1. Proximity Searches (match_phrase + slop)

### Concepto

Permite encontrar términos que aparecen **cerca** uno del otro, incluso si hay palabras en medio o el orden está alterado.

### Parámetro `slop`

- **slop=0:** Términos exactos, mismo orden (default `match_phrase`)
- **slop=1:** Permite 1 palabra intermedia o 1 cambio de posición
- **slop=2:** Permite 2 movimientos (reordenamiento o palabras intermedias)

### Ejemplo

**Query:**
```json
{
  "query": {
    "match_phrase": {
      "description": {
        "query": "spicy sauce",
        "slop": 1
      }
    }
  }
}
```

**Documentos que coinciden:**
- ✅ "spicy tomato sauce" (slop=1, 1 palabra intermedia)
- ✅ "sauce spicy" (slop=2, orden invertido)
- ❌ "spicy delicious tomato sauce" (slop=2, necesitaría slop=3)

### Implementación en JARVIS

```python
# retrieval/query_expander.py (nuevo método)
def expand_with_proximity(self, query: str, slop: int = 5) -> dict:
    """
    Combina match (flexible) + match_phrase (proximidad).

    Estrategia:
    - must: match (asegura que aparezcan los términos)
    - should: match_phrase con slop (boost si están cerca)
    """
    return {
        "bool": {
            "must": [
                {"match": {"content": query}}
            ],
            "should": [
                {"match_phrase": {"content": {"query": query, "slop": slop}}}
            ]
        }
    }
```

**Beneficio:** Documentos con términos más cercanos obtienen **mejor score**, pero no se pierden resultados si están lejos.

---

## 2. Fuzzy Search (Tolerancia a Errores)

### Concepto

Encuentra documentos incluso si el usuario **escribe mal** (typos).

### Parámetro `fuzziness`

- **fuzziness: "auto"** (recomendado):
  - Longitud 1-2: 0 ediciones (exacto)
  - Longitud 3-5: 1 edición
  - Longitud >5: 2 ediciones (máximo)

- **fuzziness: "1"** o **"2"**: Fuerza número de ediciones

### Operaciones de edición (Levenshtein)

1. **Sustitución:** `lobster` → `lob0ter`
2. **Inserción:** `live` → `olive`
3. **Eliminación:** `lobster` → `lobter`
4. **Transposición:** `lvie` → `live` (intercambio de letras adyacentes)

### Ejemplo

**Query:**
```json
{
  "query": {
    "match": {
      "content": {
        "query": "elasticsarch",  // Typo: falta 'e'
        "fuzziness": "auto"
      }
    }
  }
}
```

**Resultado:** Encuentra "elasticsearch" (1 edición: insertar 'e')

### Implementación en JARVIS

```python
# retrieval/vector_store.py (modificar)
def search_with_fuzzy(self, query: str, k: int = 10, fuzziness: str = "auto"):
    """
    Búsqueda con tolerancia a errores tipográficos.
    """
    es_query = {
        "query": {
            "match": {
                "content": {
                    "query": query,
                    "fuzziness": fuzziness,
                    "fuzzy_transpositions": True  # Habilitar intercambios
                }
            }
        },
        "size": k
    }

    results = self.es_client.search(index="jarvis_docs", body=es_query)
    return self._parse_results(results)
```

**Beneficio:** Usuario escribe "elsticsearch" → Encuentra "elasticsearch" automáticamente.

---

## 3. Synonyms (Sinónimos)

### Concepto

Términos semánticamente equivalentes se tratan como iguales en búsquedas.

### Tipos de reglas

1. **Reemplazo simple:**
   ```
   awful => terrible
   ```
   → "awful" se reemplaza por "terrible" en el índice

2. **Reemplazo a múltiples términos:**
   ```
   awesome => great, super
   ```
   → Indexa ambos en la misma posición

3. **Múltiples términos a uno:**
   ```
   elasticsearch, logstash, kibana => elk
   ```
   → Todos se reemplazan por "elk"

4. **Equivalencia (no reemplazo):**
   ```
   weird, strange
   ```
   → Ambos se indexan sin eliminar ninguno

### Configuración

**Archivo:** `config/analysis/synonyms.txt`
```
# RAG & LLM synonyms
rag, retrieval augmented generation
llm, large language model, language model
embedding, vector, dense vector
elasticsearch, elastic, es
```

**Analizador:**
```json
{
  "settings": {
    "analysis": {
      "filter": {
        "synonym_filter": {
          "type": "synonym",
          "synonyms_path": "analysis/synonyms.txt"
        }
      },
      "analyzer": {
        "synonym_analyzer": {
          "tokenizer": "standard",
          "filter": [
            "lowercase",        // IMPORTANTE: Antes de synonyms
            "synonym_filter"
          ]
        }
      }
    }
  }
}
```

### Implementación en JARVIS

```python
# retrieval/base.py (nueva clase)
class SynonymManager:
    """Gestiona sinónimos para búsquedas semánticas."""

    SYNONYMS = {
        "rag": ["retrieval augmented generation", "rag pipeline"],
        "llm": ["large language model", "language model", "gpt", "claude"],
        "embedding": ["vector", "dense vector", "embedding vector"],
        "doc": ["document", "file", "texto"]
    }

    def expand_query(self, query: str) -> list[str]:
        """
        Expande query con sinónimos.

        Ejemplo:
            "buscar en mis docs de RAG"
            → ["buscar en mis documentos de retrieval augmented generation"]
        """
        expanded_queries = [query]

        for term, synonyms in self.SYNONYMS.items():
            if term in query.lower():
                for syn in synonyms:
                    expanded_queries.append(query.lower().replace(term, syn))

        return expanded_queries
```

**Beneficio:** Usuario busca "LLM" → Encuentra documentos con "language model", "GPT", "Claude", etc.

---

## 4. Highlighting (Resaltado de Coincidencias)

### Concepto

Resalta en **HTML** las partes del texto que coincidieron con la búsqueda.

### Ejemplo

**Query:**
```json
{
  "query": {
    "match": {
      "description": "Elasticsearch story"
    }
  },
  "highlight": {
    "pre_tags": ["<strong>"],
    "post_tags": ["</strong>"],
    "fields": {
      "description": {}
    }
  }
}
```

**Resultado:**
```json
{
  "hits": [
    {
      "_source": {
        "description": "This is a great Elasticsearch tutorial with an interesting story."
      },
      "highlight": {
        "description": [
          "This is a great <strong>Elasticsearch</strong> tutorial with an interesting <strong>story</strong>."
        ]
      }
    }
  ]
}
```

### Implementación en JARVIS

```python
# retrieval/vector_store.py (modificar search)
def search_with_highlight(
    self,
    query: str,
    k: int = 10,
    fields: list[str] = ["content", "title"]
):
    """
    Búsqueda con resaltado de coincidencias.
    """
    es_query = {
        "query": {
            "multi_match": {
                "query": query,
                "fields": fields
            }
        },
        "highlight": {
            "pre_tags": ["**"],      # Markdown bold
            "post_tags": ["**"],
            "fields": {
                field: {} for field in fields
            }
        },
        "size": k
    }

    results = self.es_client.search(index="jarvis_docs", body=es_query)

    # Parse con highlights
    parsed = []
    for hit in results['hits']['hits']:
        doc = hit['_source']
        doc['_highlights'] = hit.get('highlight', {})
        parsed.append(doc)

    return parsed
```

**Uso en UI:**

```python
# jarvis_cli.py (mostrar resultados)
def display_search_results(results):
    """Muestra resultados con highlights."""
    for idx, doc in enumerate(results, 1):
        print(f"\n[{idx}] {doc['title']}")

        # Mostrar highlights si existen
        if '_highlights' in doc:
            for field, snippets in doc['_highlights'].items():
                print(f"\n  {field}:")
                for snippet in snippets:
                    print(f"    {snippet}")  # Ya tiene **texto** resaltado
        else:
            # Sin highlights, mostrar extracto normal
            print(f"  {doc['content'][:200]}...")
```

**Beneficio:** Usuario ve **exactamente dónde** aparecieron los términos buscados (como Google).

---

## Roadmap de Implementación

### Fase 1: Proximity Search (Prioridad Alta)
- [ ] Modificar `QueryExpander` para soportar `match_phrase + slop`
- [ ] Añadir parámetro `proximity_slop` en `search()` API
- [ ] Test: Búsqueda "LLM training" encuentra "training large language models"

### Fase 2: Fuzzy Search (Prioridad Alta)
- [ ] Añadir parámetro `fuzziness="auto"` en `match` queries
- [ ] Configurar `fuzzy_transpositions: true`
- [ ] Test: Búsqueda "elasticsarch" encuentra "elasticsearch"

### Fase 3: Synonyms (Prioridad Media)
- [ ] Crear archivo `config/analysis/synonyms.txt`
- [ ] Configurar analizador con `synonym_filter`
- [ ] Reindexar documentos existentes
- [ ] Test: Búsqueda "LLM" encuentra "large language model"

### Fase 4: Highlighting (Prioridad Media)
- [ ] Añadir `highlight` en queries Elasticsearch
- [ ] Modificar `display_search_results()` para mostrar highlights
- [ ] Añadir resaltado en UI desktop (HTML rich text)
- [ ] Test: Resultados muestran términos en **negrita**

---

## Referencias

- **Elasticsearch Proximity:** https://www.elastic.co/guide/en/elasticsearch/reference/current/query-dsl-match-query-phrase.html
- **Fuzziness:** https://www.elastic.co/guide/en/elasticsearch/reference/current/common-options.html#fuzziness
- **Synonyms:** https://www.elastic.co/guide/en/elasticsearch/reference/current/analysis-synonym-tokenfilter.html
- **Highlighting:** https://www.elastic.co/guide/en/elasticsearch/reference/current/highlighting.html

---

## Notas

⚠️ **Dependencias:**
- Elasticsearch debe estar corriendo (Docker o instalación local)
- Índice `jarvis_docs` debe estar configurado con analizador personalizado

💡 **Orden de implementación recomendado:**
1. **Fuzzy Search** (más fácil, mayor impacto inmediato)
2. **Proximity Search** (mejora relevancia sin config)
3. **Highlighting** (UX, sin cambios en relevancia)
4. **Synonyms** (requiere reindexación, más complejo)

---

**Estado:** Pendiente de implementación tras validar OAuth 2.0

**Fecha de creación:** 2026-04-27
**Prioridad:** Media (después de OAuth)
