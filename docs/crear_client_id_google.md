# Crear TU client_id de Google (2 minutos)

## ¿Por qué?

Los client_id públicos tienen restricciones de scopes. Para que funcione al 100%, necesitas TU PROPIO client_id.

**Solo lo haces UNA VEZ** como desarrollador, luego lo hardcodeas en la app.

---

## Pasos (2 minutos):

### 1. Crear proyecto en Google Cloud Console

Ve a: https://console.cloud.google.com/projectcreate

- Nombre: **JARVIS**
- Click **Crear**

### 2. Habilitar APIs

**Gmail API:**
https://console.cloud.google.com/apis/library/gmail.googleapis.com
→ Click **Habilitar**

**Google Drive API:**
https://console.cloud.google.com/apis/library/drive.googleapis.com
→ Click **Habilitar**

### 3. Configurar OAuth Consent Screen

Ve a: https://console.cloud.google.com/apis/credentials/consent

- User Type: **External**
- Click **Create**

**Página 1 - App information:**
- App name: **JARVIS**
- User support email: **your-email@gmail.com**
- Developer contact: **your-email@gmail.com**
- Click **Save and Continue**

**Página 2 - Scopes:**
- Click **Add or Remove Scopes**
- Busca y añade:
  - `https://www.googleapis.com/auth/gmail.modify` (leer, enviar, borrar emails)
  - `https://www.googleapis.com/auth/drive.readonly` (leer archivos de Drive)
- Click **Update**
- Click **Save and Continue**

**Página 3 - Test users:**
- Click **Add Users**
- Añade: **your-email@gmail.com**
- Click **Save and Continue**

**Página 4 - Summary:**
- Click **Back to Dashboard**

### 4. Crear OAuth Client ID

Ve a: https://console.cloud.google.com/apis/credentials

- Click **Create Credentials**
- Selecciona **OAuth client ID**
- Application type: **Desktop app**
- Name: **JARVIS Desktop**
- Click **Create**

### 5. Copiar credenciales

Se abrirá un popup con:
- **Client ID:** `xxxxx.apps.googleusercontent.com`
- **Client secret:** `yyyyy`

**Cópialos y guárdalos.**

### 6. Actualizar JARVIS

Abre el archivo:
```
/path/to/your/project\Proyectos\RAG\jarvis\tools\builtin\google_auto_oauth.py
```

Líneas 23-24, reemplaza con TUS credenciales:

```python
# TU client_id (reemplazar con el tuyo)
CLIENT_ID = "xxxxx.apps.googleusercontent.com"
CLIENT_SECRET = "yyyyy"
```

### 7. ✅ LISTO

Ahora cuando hagas click en "Conectar Google" funcionará sin restricciones.

---

## Alternativa rápida: Dame las credenciales

Si prefieres, pégame aquí el `client_id` y `client_secret` que acabas de crear y yo actualizo el archivo automáticamente.

Formato:
```
Client ID: 123456789.apps.googleusercontent.com
Client Secret: ABC-xyz123
```

---

**Tiempo total:** ~2 minutos
**Frecuencia:** UNA VEZ (luego funciona para siempre)
