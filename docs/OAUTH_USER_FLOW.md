# OAuth 2.0 - Flujo para Usuario Final

## 🎯 Objetivo: **CERO comandos de terminal**

Todo se hace desde la interfaz gráfica, como cualquier aplicación comercial.

---

## 📱 Flujo completo (Usuario final)

### Escenario 1: Primera vez (sin configuración)

```
┌─────────────────────────────────────────────┐
│  Usuario abre JARVIS                        │
└─────────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────────┐
│  Click en botón "Conectar Google"           │
└─────────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────────┐
│  Diálogo: "Configuración OAuth necesaria    │
│           ¿Abrir asistente AHORA?"          │
│           [Sí]  [No]                        │
└─────────────────────────────────────────────┘
                    ↓ (Click "Sí")
┌─────────────────────────────────────────────┐
│  🧙 WIZARD GRÁFICO SE ABRE                  │
│                                             │
│  ┌─────────────────────────────────────┐   │
│  │ Página 1: Google Setup              │   │
│  │                                      │   │
│  │ [🌐 Abrir Google Cloud Console]     │   │
│  │                                      │   │
│  │ Archivo JSON: [📁 Buscar...]        │   │
│  │                                      │   │
│  │          [Siguiente >]               │   │
│  └─────────────────────────────────────┘   │
└─────────────────────────────────────────────┘
                    ↓
            (Usuario hace click)
                    ↓
┌─────────────────────────────────────────────┐
│  ✅ Se abre Google Cloud Console            │
│     en el navegador automáticamente         │
└─────────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────────┐
│  Usuario sigue instrucciones (en pantalla): │
│  1. Crear proyecto                          │
│  2. Habilitar APIs                          │
│  3. Crear OAuth Client ID                   │
│  4. Descargar JSON                          │
└─────────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────────┐
│  Usuario vuelve al wizard                   │
│  Click "📁 Buscar..." → Selecciona JSON     │
│  Click "Siguiente >"                        │
└─────────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────────┐
│  🧙 WIZARD - Página 2: GitHub               │
│                                             │
│  ┌─────────────────────────────────────┐   │
│  │ [🌐 Abrir GitHub Token Settings]    │   │
│  │                                      │   │
│  │ Token: [ghp_...] [👁]               │   │
│  │                                      │   │
│  │  [< Atrás]      [Siguiente >]       │   │
│  └─────────────────────────────────────┘   │
└─────────────────────────────────────────────┘
                    ↓
            (Usuario hace click)
                    ↓
┌─────────────────────────────────────────────┐
│  ✅ Se abre GitHub Token Creation           │
│     en el navegador automáticamente         │
└─────────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────────┐
│  Usuario:                                   │
│  1. Crea token en GitHub                    │
│  2. Copia el token                          │
│  3. Vuelve al wizard                        │
│  4. Pega el token                           │
│  5. Click "Siguiente >"                     │
└─────────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────────┐
│  🧙 WIZARD - Página 3: Configurando...      │
│                                             │
│  ┌─────────────────────────────────────┐   │
│  │ 📧 Configurando Google...           │   │
│  │    ✅ Credenciales guardadas        │   │
│  │                                      │   │
│  │ 🐙 Configurando GitHub...            │   │
│  │    ✅ Token guardado                 │   │
│  │    ✅ Conectado! 5 repos encontrados│   │
│  │                                      │   │
│  │ [████████████████] 100%             │   │
│  │                                      │   │
│  │          [Siguiente >]               │   │
│  └─────────────────────────────────────┘   │
└─────────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────────┐
│  🧙 WIZARD - Página 4: ¡Listo! 🎉          │
│                                             │
│  ┌─────────────────────────────────────┐   │
│  │ ✅ Configuración completada          │   │
│  │                                      │   │
│  │ Ya puedes usar JARVIS con:          │   │
│  │ • Gmail                              │   │
│  │ • Google Drive                       │   │
│  │ • GitHub                             │   │
│  │                                      │   │
│  │ Próximos pasos: Cierra este wizard  │   │
│  │ y haz clic en 'Conectar Google'     │   │
│  │                                      │   │
│  │          [Finalizar]                 │   │
│  └─────────────────────────────────────┘   │
└─────────────────────────────────────────────┘
                    ↓ (Click "Finalizar")
┌─────────────────────────────────────────────┐
│  Wizard se cierra                           │
│  Usuario vuelve a app principal             │
└─────────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────────┐
│  Diálogo: "OAuth configurado correctamente. │
│            Ahora vamos a autorizar JARVIS   │
│            con tu cuenta Google..."         │
│                                             │
│            [OK]                             │
└─────────────────────────────────────────────┘
                    ↓ (Click "OK")
┌─────────────────────────────────────────────┐
│  ✅ SE ABRE NAVEGADOR AUTOMÁTICAMENTE       │
│     (OAuth flow de Google)                  │
└─────────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────────┐
│  Usuario autoriza en navegador:            │
│  - Selecciona cuenta Google                │
│  - Acepta permisos                          │
│  - Google redirige → Token guardado        │
└─────────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────────┐
│  Diálogo: "✅ Google conectado              │
│                                             │
│            Gmail y Google Drive conectados  │
│            exitosamente."                   │
│                                             │
│            [OK]                             │
└─────────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────────┐
│  🎉 ¡LISTO! Usuario puede usar JARVIS       │
└─────────────────────────────────────────────┘
```

---

### Escenario 2: Ya configurado (futuras veces)

```
┌─────────────────────────────────────────────┐
│  Usuario abre JARVIS                        │
└─────────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────────┐
│  Click en botón "Conectar Google"           │
└─────────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────────┐
│  Credenciales YA EXISTEN                    │
│  → Salta wizard directamente                │
└─────────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────────┐
│  Diálogo: "Se abrirá el navegador para      │
│            autorizar JARVIS."               │
│                                             │
│            [OK]                             │
└─────────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────────┐
│  ✅ SE ABRE NAVEGADOR (si token expiró)     │
│                                             │
│  O                                          │
│                                             │
│  ✅ USA TOKEN GUARDADO (si válido)          │
└─────────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────────┐
│  Diálogo: "✅ Google conectado exitosamente"│
└─────────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────────┐
│  🎉 ¡LISTO! (sin wizard, automático)        │
└─────────────────────────────────────────────┘
```

---

## 📋 Comparación: Antes vs Ahora

| **Aspecto** | **Antes (NO funcionaba)** | **Ahora (Usuario final)** |
|-------------|---------------------------|---------------------------|
| **Setup inicial** | Comandos de terminal | Wizard gráfico completo |
| **Instrucciones** | README largo | Paso a paso en pantalla |
| **Navegador** | Usuario abre manualmente | Se abre automáticamente |
| **Credenciales** | Usuario copia rutas | Selector de archivos |
| **Validación** | Sin feedback | Test automático con feedback |
| **Errores** | "Ejecuta python setup..." | "Haz clic de nuevo" |
| **UX** | Técnica (desarrollador) | Simple (usuario final) |

---

## 🎯 Ventajas del nuevo flujo

### ✅ Usuario final (NO técnico)

1. **Sin terminal:** Todo gráfico
2. **Guiado:** Wizard paso a paso
3. **Automático:** Abre URLs automáticamente
4. **Validado:** Prueba conexión al terminar
5. **Feedback:** Mensajes claros en cada paso
6. **Reversible:** Puede volver atrás en el wizard

### ✅ Desarrollador (tú)

1. **Código modular:** `oauth_wizard_ui.py` separado
2. **Reutilizable:** Se puede llamar desde cualquier parte
3. **Testeable:** `test_oauth_wizard.bat` para probar
4. **Mantenible:** Cada página del wizard es una clase
5. **Extensible:** Fácil añadir más pasos/validaciones

---

## 🔧 Archivos involucrados

```
RAG/
├── app_desktop_full.py         # Botón "Conectar Google" modificado ✅
├── oauth_wizard_ui.py          # Wizard gráfico (NUEVO) ✅
├── test_oauth_wizard.bat       # Test del wizard (NUEVO) ✅
├── OAUTH_USER_FLOW.md          # Este archivo (NUEVO) ✅
└── jarvis/tools/builtin/
    ├── gmail_oauth_tool.py     # Herramienta Gmail ✅
    ├── gdrive_oauth_tool.py    # Herramienta Drive ✅
    └── github_oauth_tool.py    # Herramienta GitHub ✅
```

---

## 🚀 Cómo probar

### Test del wizard standalone

```bash
# Opción 1: Doble click en archivo
test_oauth_wizard.bat

# Opción 2: Ejecutar directamente
python oauth_wizard_ui.py
```

### Test desde app principal

```bash
python app_desktop_full.py
```

1. Click "Conectar Google"
2. Click "Sí" en el diálogo
3. Wizard se abre automáticamente
4. Sigue los pasos

---

## ❓ Preguntas frecuentes (FAQ)

### ¿Qué pasa si cierro el wizard antes de terminar?

No pasa nada. La configuración NO se guarda hasta que completes todos los pasos. Puedes volver a abrirlo cuando quieras.

### ¿Puedo saltarme Google o GitHub?

Actualmente el wizard configura ambos. Si solo quieres uno, puedes:
- Completar solo las páginas que necesites
- O cerrar el wizard y configurar manualmente (modo avanzado)

### ¿Los tokens se guardan de forma segura?

Sí:
- **Google:** Token guardado en `~/.jarvis/tokens/` (encriptado por librería OAuth)
- **GitHub:** Token guardado en `~/.jarvis/.env` (solo tu usuario tiene acceso)

### ¿Qué pasa si mi token expira?

- **Google:** Se renueva **automáticamente** (JARVIS abre navegador solo si falla)
- **GitHub:** Los tokens no expiran (a menos que los configures con fecha límite)

---

**Última actualización:** 2026-04-27
**Versión:** 2.0 (Usuario final, cero terminal)
