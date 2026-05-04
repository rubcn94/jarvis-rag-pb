# Flujo OAuth 2.0 en JARVIS UI

## Diagrama del flujo completo

```
┌─────────────────────────────────────────────────────────────┐
│                    USUARIO FINAL                            │
└─────────────────────────────────────────────────────────────┘
                            │
                            │ (1) Click en botón
                            ▼
┌─────────────────────────────────────────────────────────────┐
│              UI BUTTONS (app_desktop_full.py)               │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  [Conectar Google]              [Conectar GitHub]          │
│         │                               │                   │
│         ▼                               ▼                   │
│  _connect_google()              _connect_github()          │
│                                                             │
└─────────────────────────────────────────────────────────────┘
                            │
                            │ (2) Verificar credenciales
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                    VERIFICACIÓN                             │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  GOOGLE:                       GITHUB:                      │
│  ✓ config/gmail_credentials.json   ✓ ~/.jarvis/.env       │
│  ✓ config/gdrive_credentials.json  ✓ GITHUB_TOKEN=...      │
│                                                             │
│  Si NO existe → Mostrar guía setup                         │
│  Si existe → Continuar                                      │
│                                                             │
└─────────────────────────────────────────────────────────────┘
                            │
                            │ (3) Ejecutar OAuth tool
                            ▼
┌─────────────────────────────────────────────────────────────┐
│              OAUTH TOOLS (jarvis/tools/builtin/)            │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  GmailOAuthTool()           GitHubOAuthTool()              │
│  GDriveOAuthTool()                 │                        │
│         │                          │                        │
│         ▼                          ▼                        │
│  _get_credentials()         _get_token()                   │
│                                                             │
└─────────────────────────────────────────────────────────────┘
                            │
                            │ (4) Flujo OAuth
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                    OAUTH FLOW                               │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  GOOGLE (Primera vez):                                      │
│  1. Leer config/gmail_credentials.json                     │
│  2. Abrir navegador automático (puerto local)              │
│  3. Usuario autoriza en Google                             │
│  4. Google redirige con token                              │
│  5. Guardar en ~/.jarvis/tokens/gmail_token.pickle         │
│                                                             │
│  GOOGLE (Futuras veces):                                    │
│  1. Leer ~/.jarvis/tokens/gmail_token.pickle               │
│  2. Si expiró → Renovar automático                         │
│  3. Usar token directamente                                │
│                                                             │
│  GITHUB:                                                    │
│  1. Leer GITHUB_TOKEN de ~/.jarvis/.env                    │
│  2. Usar directamente (no expira)                          │
│                                                             │
└─────────────────────────────────────────────────────────────┘
                            │
                            │ (5) Test connection
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                    API CALLS                                │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  GMAIL:                                                     │
│  gmail.execute(operation="list", max_results=1)            │
│  → GET https://gmail.googleapis.com/gmail/v1/users/me/...  │
│                                                             │
│  GITHUB:                                                    │
│  github.execute(operation="list_repos", max_results=5)     │
│  → GET https://api.github.com/user/repos                   │
│                                                             │
└─────────────────────────────────────────────────────────────┘
                            │
                            │ (6) Mostrar resultado
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                    UI FEEDBACK                              │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  SUCCESS:                                                   │
│  ✅ "Gmail y Google Drive conectados exitosamente"         │
│  ✅ "Token guardado y validado. Encontrados X repos"       │
│                                                             │
│  ERROR:                                                     │
│  ❌ "No se pudo conectar: [error]"                          │
│  💡 "Ejecuta: python setup_oauth.py"                        │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

---

## Detalles técnicos

### Botón "Conectar Google"

**Archivo:** `app_desktop_full.py`
**Función:** `_connect_google()`

**Flujo:**
1. Verifica si existen credenciales OAuth:
   - `config/gmail_credentials.json`
   - `config/gdrive_credentials.json`

2. **Si NO existen:**
   - Muestra diálogo explicativo
   - Ofrece abrir `OAUTH_SETUP.md`
   - Indica ejecutar `python setup_oauth.py`

3. **Si existen:**
   - Instancia `GmailOAuthTool()`
   - Ejecuta `gmail.execute(operation="list", max_results=1)`
   - **Primera vez:** Se abre navegador para autorizar
   - **Futuras veces:** Usa token guardado
   - Muestra resultado en diálogo

### Botón "Conectar GitHub"

**Archivo:** `app_desktop_full.py`
**Función:** `_connect_github()`

**Flujo:**
1. Verifica si existe token en `~/.jarvis/.env`

2. **Si ya existe:**
   - Ofrece probarlo o reemplazarlo
   - Si el usuario elige probar:
     - Ejecuta `github.execute(operation="list_repos")`
     - Muestra repos del usuario
   - Si elige reemplazar → Continúa al paso 3

3. **Si NO existe o quiere reemplazar:**
   - Muestra diálogo con campo de texto
   - Link a https://github.com/settings/tokens/new
   - Usuario pega token
   - Llama `_save_github_token()`

4. **En `_save_github_token()`:**
   - Valida formato (`ghp_...` o `github_pat_...`)
   - Guarda en `~/.jarvis/.env`
   - Actualiza `os.environ['GITHUB_TOKEN']`
   - **Prueba conexión:**
     - Ejecuta `github.execute(operation="list_repos")`
     - Muestra resultado con nombres de repos

---

## Archivos involucrados

```
RAG/
├── app_desktop_full.py           # UI buttons (modificado ✅)
├── setup_oauth.py                 # Asistente configuración (nuevo ✅)
├── install_oauth.bat              # Instalación 1-click (nuevo ✅)
├── test_oauth_buttons.py          # Test de botones (nuevo ✅)
├── OAUTH_SETUP.md                 # Guía completa (nuevo ✅)
├── OAUTH_QUICKSTART.txt           # Resumen rápido (nuevo ✅)
├── OAUTH_FLOW.md                  # Este archivo (nuevo ✅)
├── config/
│   ├── gmail_credentials.json    # OAuth client ID/secret (usuario crea)
│   └── gdrive_credentials.json   # OAuth client ID/secret (usuario crea)
├── jarvis/tools/builtin/
│   ├── gmail_oauth_tool.py       # Herramienta Gmail (nuevo ✅)
│   ├── gdrive_oauth_tool.py      # Herramienta Drive (nuevo ✅)
│   └── github_oauth_tool.py      # Herramienta GitHub (nuevo ✅)
└── ~/.jarvis/
    ├── .env                       # GITHUB_TOKEN=ghp_...
    └── tokens/
        ├── gmail_token.pickle     # Token OAuth Gmail (auto-generado)
        └── gdrive_token.pickle    # Token OAuth Drive (auto-generado)
```

---

## Diferencias vs implementación anterior

| **Antes (no funcionaba)**        | **Ahora (funciona)**                |
|----------------------------------|-------------------------------------|
| URL OAuth incompleta (sin client_id) | Usa credenciales de `config/` |
| Abría navegador sin flujo completo | Flujo OAuth completo automático |
| No guardaba tokens               | Tokens guardados en `~/.jarvis/`  |
| No renovaba tokens expirados     | Renovación automática             |
| GitHub solo guardaba token       | GitHub también prueba conexión    |
| Sin validación                   | Valida formato + test API         |
| Sin feedback al usuario          | Diálogos informativos completos   |

---

## Testing

### Test rápido (sin UI):
```bash
python test_oauth_buttons.py
```

### Test completo (con UI):
```bash
python app_desktop_full.py
```

1. Click en "Conectar Google"
2. Si es primera vez → Sigue instrucciones
3. Si ya configurado → Autoriza en navegador
4. Verifica mensaje de éxito

Repite para "Conectar GitHub"

---

## Troubleshooting desde UI

### Error: "Configuración OAuth 2.0 necesaria"

**Causa:** No existen credenciales en `config/`

**Solución:**
1. Click "Sí" en el diálogo
2. Se abre `OAUTH_SETUP.md`
3. Ejecuta: `python setup_oauth.py`
4. Sigue el asistente
5. Vuelve a la UI y click "Conectar Google"

### Error: "No se pudo conectar con Google"

**Causa:** Credenciales inválidas o OAuth no autorizado

**Solución:**
1. Verifica `config/gmail_credentials.json` es válido
2. Re-descarga desde Google Cloud Console
3. Ejecuta: `python setup_oauth.py` de nuevo

### Error: "Token inválido" (GitHub)

**Causa:** Token expirado o sin permisos

**Solución:**
1. Genera nuevo token: https://github.com/settings/tokens/new
2. Scopes necesarios: `repo`, `workflow`, `gist`
3. Pega en el diálogo UI
4. Click "Guardar y Probar"

---

## Seguridad

✅ **Tokens locales:** Guardados en `~/.jarvis/` (solo usuario tiene acceso)
✅ **Permisos mínimos:** Solo lectura para Gmail/Drive
✅ **Renovación automática:** No necesitas re-autorizar manualmente
✅ **Sin hardcoding:** Credenciales en archivos separados (no en código)
✅ **Validación:** Formato y test de conexión antes de guardar

---

**Última actualización:** 2026-04-27
