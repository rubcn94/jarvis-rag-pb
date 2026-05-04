# OAuth 2.0 Setup para JARVIS

## TL;DR - Inicio rápido

```bash
# 1. Instalar dependencias
pip install -r requirements.txt

# 2. Ejecutar asistente de configuración
python setup_oauth.py

# 3. ¡Listo! JARVIS abrirá el navegador automáticamente la primera vez
```

---

## ¿Por qué necesito esto?

Google bloqueó las **contraseñas de aplicación** tradicionales y ahora requiere **OAuth 2.0** para acceder a Gmail y Drive.

JARVIS necesita **credenciales OAuth** para poder:

- **Gmail:** Leer y enviar emails
- **Google Drive:** Descargar documentos para ingesta RAG
- **GitHub:** Crear PRs, commits, issues, etc.

---

## Setup paso a paso

### Opción 1: Asistente automático (recomendado)

```bash
python setup_oauth.py
```

El asistente te guiará paso a paso.

### Opción 2: Manual (si prefieres control total)

#### Para Google (Gmail + Drive)

1. **Crear proyecto en Google Cloud:**
   - https://console.cloud.google.com/projectcreate
   - Nombre: "JARVIS OAuth"

2. **Habilitar APIs:**
   - Gmail API: https://console.cloud.google.com/apis/library/gmail.googleapis.com
   - Drive API: https://console.cloud.google.com/apis/library/drive.googleapis.com

3. **Configurar OAuth Consent Screen:**
   - https://console.cloud.google.com/apis/credentials/consent
   - User Type: **External** → Create
   - App name: "JARVIS"
   - Añadir tu email como **test user**

4. **Crear credenciales OAuth:**
   - https://console.cloud.google.com/apis/credentials
   - Create Credentials → OAuth client ID
   - Application type: **Desktop app**
   - Descargar JSON

5. **Guardar credenciales:**
   ```bash
   # Copiar el JSON descargado a:
   /path/to/your/project\Proyectos\RAG\config\gmail_credentials.json
   /path/to/your/project\Proyectos\RAG\config\gdrive_credentials.json
   # (mismo archivo, dos copias)
   ```

#### Para GitHub

1. **Crear Personal Access Token:**
   - https://github.com/settings/tokens/new
   - Note: "JARVIS GitHub Access"
   - Scopes: `repo`, `workflow`, `gist`
   - Generate token

2. **Guardar token:**
   ```bash
   # Crear archivo ~/.jarvis/.env
   echo "GITHUB_TOKEN=ghp_tu_token_aqui" > %USERPROFILE%\.jarvis\.env
   ```

---

## ¿Qué pasa la primera vez que uso JARVIS?

### Gmail / Drive

1. JARVIS ejecuta el comando (ej: listar emails)
2. **Se abre el navegador automáticamente**
3. Te pide autorizar con tu cuenta Google
4. Aceptas → **Token guardado en `~/.jarvis/tokens/`**
5. **Futuras ejecuciones:** No pide autorización (token guardado)

### GitHub

1. JARVIS lee el token de `~/.jarvis/.env`
2. **Sin navegador, sin autorización:** Funciona directamente

---

## Herramientas disponibles

Una vez configurado, puedes usar:

### `gmail_oauth`

```python
# Listar emails
jarvis.execute_tool("gmail_oauth", operation="list", max_results=10)

# Buscar emails
jarvis.execute_tool("gmail_oauth", operation="search", query="from:example@gmail.com is:unread")

# Leer email específico
jarvis.execute_tool("gmail_oauth", operation="read", message_id="abc123")

# Enviar email
jarvis.execute_tool("gmail_oauth",
    operation="send",
    to="destinatario@example.com",
    subject="Hola",
    body="Mensaje desde JARVIS"
)
```

### `gdrive_oauth`

```python
# Listar archivos
jarvis.execute_tool("gdrive_oauth", operation="list", max_results=50)

# Buscar PDFs
jarvis.execute_tool("gdrive_oauth",
    operation="search",
    query="name contains 'informe'",
    mime_type="application/pdf"
)

# Descargar archivo para RAG
jarvis.execute_tool("gdrive_oauth",
    operation="download",
    file_id="1abc123xyz",
    download_path="./docs/informe.pdf"
)

# Ver metadata
jarvis.execute_tool("gdrive_oauth", operation="get_metadata", file_id="1abc123xyz")
```

### `github_oauth`

```python
# Listar repos
jarvis.execute_tool("github_oauth", operation="list_repos")

# Listar commits
jarvis.execute_tool("github_oauth", operation="list_commits", repo="owner/repo")

# Crear issue
jarvis.execute_tool("github_oauth",
    operation="create_issue",
    repo="owner/repo",
    title="Bug encontrado",
    body="Descripción del bug"
)

# Crear Pull Request
jarvis.execute_tool("github_oauth",
    operation="create_pr",
    repo="owner/repo",
    title="Nueva feature",
    body="Descripción de la PR",
    head="feature-branch",
    base="main"
)
```

---

## Troubleshooting

### Error: "Missing required parameter: client_id"

**Causa:** No tienes configuradas las credenciales OAuth.

**Solución:** Ejecuta `python setup_oauth.py`

### Error: "Failed to obtain Google OAuth credentials"

**Causa:** Archivo de credenciales no existe o es inválido.

**Solución:**
1. Verifica que existe: `config/gmail_credentials.json`
2. Re-descarga desde Google Cloud Console
3. Ejecuta `python setup_oauth.py` de nuevo

### Error: "No GitHub token available"

**Causa:** Token no configurado.

**Solución:**
```bash
# Opción 1: Variable de entorno
echo "GITHUB_TOKEN=ghp_tu_token" > %USERPROFILE%\.jarvis\.env

# Opción 2: Pasar token directamente
jarvis.execute_tool("github_oauth", operation="list_repos", token="ghp_tu_token")
```

### El navegador no se abre (Google OAuth)

**Causa:** Puerto bloqueado o firewall.

**Solución:**
1. Verifica que el puerto `8080` esté libre
2. Desactiva temporalmente el firewall
3. Ejecuta de nuevo el comando que requiere OAuth

### Token expirado (Google)

**Solución:** JARVIS renueva automáticamente. Si falla:
```bash
# Borrar token guardado para forzar re-autorización
del %USERPROFILE%\.jarvis\tokens\gmail_token.pickle
del %USERPROFILE%\.jarvis\tokens\gdrive_token.pickle
```

---

## Seguridad

- **Tokens guardados localmente:** `~/.jarvis/tokens/` (solo tú tienes acceso)
- **Permisos mínimos:** JARVIS solo pide los scopes necesarios
- **Renovación automática:** Los tokens se renuevan antes de expirar
- **No se comparten:** Los tokens nunca salen de tu máquina

---

## Referencias

- **Gmail API:** https://developers.google.com/gmail/api
- **Drive API:** https://developers.google.com/drive/api
- **GitHub API:** https://docs.github.com/en/rest
- **OAuth 2.0:** https://oauth.net/2/

---

**¿Problemas?** Abre un issue o revisa los logs en `JARVIS.log`
