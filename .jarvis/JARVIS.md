# JARVIS - Memoria Persistente

> Este archivo almacena el contexto y preferencias de JARVIS para recordar entre sesiones.

---

## 👤 Usuario

**Nombre:** Ruben
**Edad:** 31
**Ubicación:** Barcelona

**Contexto profesional:**
- Estudiante ASIR (completado)
- Buscando prácticas FCT
- Objetivo: SOC Analyst → AI Security Specialist

---

## 📂 Directorios Importantes

### Proyectos Principales
- **RAG System:** `/path/to/your/project\Proyectos\RAG`
- **Security+ Study:** `D:\Recursos\Sec+`
- **Home Lab:** `D:\Users\cra\Desktop\Lab_SecPlus_pfSense`
- **AI Security Research:** `D:\Users\cra\Desktop\AI-Security-Research`

### Directorios Frecuentes
- Proyectos: `/path/to/your/project\Proyectos`
- Desktop: `/path/to/your/project\Desktop`
- Documentos: `D:\Users\cra\Documents`

---

## ⚙️ Preferencias

### Idioma
- **Principal:** Español
- **Términos técnicos:** Inglés cuando sea estándar de la industria

### Comunicación
- Explicaciones concisas y directas
- Sin rodeos innecesarios
- Formato Markdown compatible con Notion

### Herramientas Preferidas
- **Editor:** VS Code
- **Terminal:** PowerShell / CMD
- **Navegador:** Brave
- **Python:** 3.x

---

## 🧠 Contexto del Proyecto RAG

### Estado Actual
- ✅ JARVIS integrado con LLM (Llama 3.2:3b)
- ✅ Responde siempre en español
- ✅ UI no bloqueante (threading)
- ✅ Caché de embeddings
- ✅ 18 herramientas disponibles
- ✅ Sistema de memoria persistente
- ✅ Integración Claude Code

### Herramientas Implementadas
1. File: read, list, info, open_directory
2. System: info, processes, process_info
3. Application: open, close, open_claude_code
4. Search: files, content, hybrid
5. RAG: ingest, search, list, delete, stats

---


## 🎯 Preferencias de Aplicaciones
```json
{
  "cysa": {
    "path": "C:\\Users\\cra\\test\\cysa+",
    "type": "directory",
    "count": 2,
    "last_used": "2026-04-26T00:22:08.027458"
  },
  "gmail": {
    "path": "https://mail.google.com",
    "type": "web_service",
    "count": 2,
    "last_used": "2026-04-26T20:51:20.269102"
  }
}
```


## 📝 Notas de Sesión

### 2026-04-22 - Sesión 1
- Implementada integración JARVIS + LLM
- Configurado idioma español
- Optimizaciones de rendimiento (60% más rápido)
- Añadida herramienta `open_directory`

### 2026-04-22 - Sesión 2
- ✅ Sistema de memoria persistente JARVIS.md implementado
- ✅ Herramienta `open_claude_code` creada
- ✅ Resolución automática de aliases de directorios
- ✅ Tests de integración completos (100% passed)

---

## 🎯 Tareas Pendientes

- [x] Implementar sistema de memoria persistente
- [x] Añadir herramienta para abrir Claude Code
- [ ] Pre-carga de embedder al inicio de la app
- [ ] Streaming de respuestas LLM
- [ ] Incluir contexto de memoria en prompts LLM
- [ ] Comandos para editar JARVIS.md desde voz

---

## 🔧 Configuración Técnica

### LLM
- Provider: Ollama (local)
- Model: llama3.2:3b
- Temperature: 0.7
- Max tokens: 500

### RAG
- Embeddings: all-MiniLM-L6-v2
- Chunk size: 700
- Chunk overlap: 70
- Top-k: 3

### Seguridad
- Permission level: NORMAL
- Audit logging: Enabled
- Sensitive files: Blocked

---

**Última actualización:** 2026-04-22
**Versión JARVIS:** 1.0
