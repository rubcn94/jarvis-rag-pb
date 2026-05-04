# 📚 ÍNDICE DE DOCUMENTACIÓN - JARVIS RAG

**¿No sabes qué leer? Empieza aquí.**

---

## 🚀 EMPEZAR RÁPIDO

### Si es tu primera vez instalando JARVIS:
→ **`INSTRUCCIONES_INSTALACION.md`** (Instalación paso a paso)

### Si ya tienes JARVIS y quieres usarlo:
→ **`INICIO_RAPIDO.md`** (Guía rápida de uso diario)

---

## 📖 DOCUMENTACIÓN POR CATEGORÍA

### **Instalación y Configuración**
- `INSTRUCCIONES_INSTALACION.md` → Instalación completa en nuevo PC
- `OAUTH_SETUP.md` → Configurar Gmail/Drive con OAuth 2.0
- `GOOGLE_DRIVE_SETUP.md` → Configuración específica de Google Drive
- `crear_client_id_google.md` → Crear credenciales OAuth en Google Cloud

### **Uso Diario**
- `INICIO_RAPIDO.md` → ⭐ Guía rápida de uso (START HERE)
- `START_HERE.md` → Inicio rápido de control por voz
- `ESTRUCTURA_PROYECTO.md` → Entender la organización del proyecto

### **Funcionalidades Específicas**

#### Control por Voz
- `VOICE_DAEMON_GUIDE.md` → Guía completa del daemon de voz
- `VOICE_TROUBLESHOOTING.md` → Resolver problemas de voz
- `START_HERE.md` → Quick start de voz

#### Gmail y Drive
- `OAUTH_SETUP.md` → Configurar acceso a Gmail/Drive
- `GMAIL_USUARIO_FINAL.md` → Usar Gmail desde JARVIS
- `GMAIL_CLEANER_INTEGRATION.md` → Limpiar Gmail con JARVIS
- `GOOGLE_DRIVE_SETUP.md` → Buscar y descargar desde Drive

#### OAuth y Seguridad
- `OAUTH_SETUP.md` → Configuración completa OAuth 2.0
- `OAUTH_FLOW.md` → Flujo técnico de OAuth
- `OAUTH_USER_FLOW.md` → Flujo desde perspectiva del usuario
- `PRIVACY.md` → Política de privacidad
- `TERMS_OF_SERVICE.md` → Términos de servicio

### **Documentación Técnica**

#### Arquitectura
- `ARQUITECTURA_RAG_COMPLETA.md` → Arquitectura completa del sistema RAG
- `FLUJO_JARVIS.md` → Flujo de ejecución de comandos
- `REFERENCIA_RAPIDA_FUNCIONES.md` → ⭐ Guía condensada de funciones (para developers)
- `ESTRUCTURA_PROYECTO.md` → Organización de carpetas y archivos

#### Optimización y Desarrollo
- `OPTIMIZACION_RAG.md` → Optimizaciones de rendimiento RAG
- `SECURITY_AUDIT.md` → Auditoría de seguridad del sistema
- `PENDING_ELASTICSEARCH_FEATURES.md` → Features pendientes (Elasticsearch-like)

#### Features Específicas (docs/features/)
- `URL_OPENING_FEATURE.md` → Feature de apertura de URLs
- `OPEN_DIRECTORY_FEATURE.md` → Feature de apertura de directorios
- `GIT_COMMIT_INTERACTIVO.md` → Feature de commits Git
- `MEMORIA_PERSISTENTE_Y_CLAUDE_CODE.md` → Feature de memoria persistente

#### Guías (docs/guides/)
- `TOOL_SYSTEM_GUIDE.md` → Sistema de herramientas
- `GLOBAL_SEARCH_GUIDE.md` → Sistema de búsqueda global
- `PERFORMANCE_OPTIMIZATION.md` → Optimizaciones de rendimiento
- `JARVIS_LLM_INTEGRATION.md` → Integración con LLMs

### **Histórico y Cambios**
- `CHANGELOG_2026-04-30.md` → Últimos cambios (30/04/2026)

---

## 🎯 ¿QUÉ LEER SEGÚN TU CASO?

### Caso 1: Nuevo usuario (nunca usé JARVIS)
1. `INSTRUCCIONES_INSTALACION.md` → Instalar
2. `INICIO_RAPIDO.md` → Empezar a usar
3. `VOICE_DAEMON_GUIDE.md` → (Opcional) Activar control por voz

### Caso 2: Ya tengo JARVIS, quiero usar Gmail/Drive
1. `OAUTH_SETUP.md` → Configurar OAuth
2. `GMAIL_USUARIO_FINAL.md` → Usar Gmail
3. `GOOGLE_DRIVE_SETUP.md` → Usar Drive

### Caso 3: Problemas con el control por voz
1. `VOICE_TROUBLESHOOTING.md` → Resolver problemas
2. `VOICE_DAEMON_GUIDE.md` → Guía completa

### Caso 4: Quiero desarrollar/modificar JARVIS
1. `REFERENCIA_RAPIDA_FUNCIONES.md` → ⭐ Mapa de funciones
2. `ARQUITECTURA_RAG_COMPLETA.md` → Entender arquitectura
3. `ESTRUCTURA_PROYECTO.md` → Organización del código
4. `docs/guides/TOOL_SYSTEM_GUIDE.md` → Sistema de tools

### Caso 5: Quiero optimizar el rendimiento
1. `OPTIMIZACION_RAG.md` → Optimizaciones RAG
2. `docs/guides/PERFORMANCE_OPTIMIZATION.md` → Optimizaciones generales

### Caso 6: Auditar seguridad
1. `SECURITY_AUDIT.md` → Auditoría completa
2. `PRIVACY.md` → Política de privacidad

---

## 📂 ESTRUCTURA DE DOCUMENTACIÓN

```
docs/
├── INDEX.md (este archivo)                    ⭐ EMPIEZA AQUÍ
│
├── 🚀 Quick Start
│   ├── INICIO_RAPIDO.md                       (Uso diario)
│   ├── START_HERE.md                          (Control por voz)
│   └── INSTRUCCIONES_INSTALACION.md           (Primera instalación)
│
├── 🎤 Control por Voz
│   ├── VOICE_DAEMON_GUIDE.md
│   └── VOICE_TROUBLESHOOTING.md
│
├── 📧 Gmail y Drive
│   ├── OAUTH_SETUP.md
│   ├── GMAIL_USUARIO_FINAL.md
│   ├── GMAIL_CLEANER_INTEGRATION.md
│   ├── GOOGLE_DRIVE_SETUP.md
│   └── crear_client_id_google.md
│
├── 🔐 OAuth y Seguridad
│   ├── OAUTH_FLOW.md
│   ├── OAUTH_USER_FLOW.md
│   ├── PRIVACY.md
│   ├── TERMS_OF_SERVICE.md
│   └── SECURITY_AUDIT.md
│
├── 🏗️ Arquitectura
│   ├── ARQUITECTURA_RAG_COMPLETA.md
│   ├── FLUJO_JARVIS.md
│   ├── ESTRUCTURA_PROYECTO.md
│   └── REFERENCIA_RAPIDA_FUNCIONES.md         ⭐ DEVELOPERS
│
├── ⚡ Optimización
│   ├── OPTIMIZACION_RAG.md
│   └── PENDING_ELASTICSEARCH_FEATURES.md
│
├── 📝 Histórico
│   └── CHANGELOG_2026-04-30.md
│
├── features/                                   (Features específicas)
│   ├── URL_OPENING_FEATURE.md
│   ├── OPEN_DIRECTORY_FEATURE.md
│   ├── GIT_COMMIT_INTERACTIVO.md
│   └── MEMORIA_PERSISTENTE_Y_CLAUDE_CODE.md
│
└── guides/                                     (Guías técnicas)
    ├── TOOL_SYSTEM_GUIDE.md
    ├── GLOBAL_SEARCH_GUIDE.md
    ├── PERFORMANCE_OPTIMIZATION.md
    └── JARVIS_LLM_INTEGRATION.md
```

---

## 🔥 TOP 5 DOCUMENTOS MÁS ÚTILES

1. **`INICIO_RAPIDO.md`** → Para empezar a usar JARVIS rápidamente
2. **`REFERENCIA_RAPIDA_FUNCIONES.md`** → Para developers (mapa de funciones)
3. **`VOICE_TROUBLESHOOTING.md`** → Resolver problemas comunes de voz
4. **`OAUTH_SETUP.md`** → Configurar Gmail/Drive correctamente
5. **`ESTRUCTURA_PROYECTO.md`** → Entender organización del código

---

## 💡 TIPS

- **Si no encuentras algo:** Busca con Ctrl+F en este archivo
- **Si un doc está desactualizado:** Fecha de última actualización al final de cada documento
- **Si necesitas ayuda:** Ejecuta `python tools/verify_install.py` para diagnóstico

---

**Última actualización:** 2025-05-01
