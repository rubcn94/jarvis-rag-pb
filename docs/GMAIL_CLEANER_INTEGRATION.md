# 📧 Gmail Cleaner Integration

**GmailCleaner está ahora completamente integrado en JARVIS RAG Desktop!**

## ✨ Características

- ✅ **Gestión multi-cuenta** - Ilimitadas cuentas Gmail
- ✅ **Quick Delete** - Elimina spam + trash en 1 click
- ✅ **Limpieza selectiva** - Limpia cuentas individuales
- ✅ **Limpieza completa** - Todas las cuentas con settings personalizados
- ✅ **Interfaz gráfica moderna** - Integrada en la app RAG Desktop
- ✅ **Herramienta JARVIS** - Disponible para el orquestador de IA

---

## 🚀 Cómo Usar

### Opción 1: Interfaz Gráfica (Recomendado)

1. **Ejecuta la aplicación RAG Desktop:**
   ```bash
   cd /path/to/your/project\Proyectos\RAG
   python app_desktop_full.py
   ```

2. **Ve a la pestaña "📧 Gmail Cleaner"**

3. **Configura tus cuentas:**
   - Click en "📁 Open Credentials Folder"
   - Añade archivos de credenciales (ver instrucciones abajo)
   - Click en "🔄 Refresh Accounts"

4. **Elige tu modo de limpieza:**

   **⚡ DELETE SPAM & TRASH NOW** (Rápido)
   - Elimina spam + trash de todas las cuentas
   - Sin confirmaciones adicionales
   - Ideal para limpieza diaria

   **🎯 Clean Selected Account** (Individual)
   - Selecciona una cuenta de la lista
   - Aplica todos los settings configurados
   - Útil para mantener cuentas específicas

   **🧹 Full Clean All Accounts** (Completo)
   - Limpia todas las cuentas
   - Usa todos los settings (spam, trash, promotions)
   - Opción más exhaustiva

### Opción 2: Herramienta JARVIS (Programático)

Puedes usar Gmail Cleaner desde el orquestador JARVIS:

```python
from jarvis.tools.builtin import GmailCleanerTool

tool = GmailCleanerTool()

# Quick clean (spam + trash)
result = tool.execute(operation="quick_clean")
print(result.data if result.success else result.error)

# Clean specific account
result = tool.execute(
    operation="clean_account",
    email="user@gmail.com",
    clean_spam=True,
    clean_trash=True,
    delete_promotions=False,
    days_old=0
)
print(result.data if result.success else result.error)

# Full clean with settings
result = tool.execute(
    operation="full_clean",
    clean_spam=True,
    clean_trash=True,
    delete_promotions=True,
    days_old=30  # Solo emails más antiguos de 30 días
)
```

---

## 🔧 Configuración Inicial

### 1. Obtener Credenciales de Google Cloud

1. Ve a [Google Cloud Console](https://console.cloud.google.com/)
2. Crea un nuevo proyecto
3. Habilita **Gmail API**:
   - APIs & Services → Library
   - Busca "Gmail API"
   - Click "Enable"
4. Crea credenciales OAuth 2.0:
   - APIs & Services → Credentials
   - Create Credentials → OAuth client ID
   - Application type: **Desktop app**
   - Descarga el JSON

### 2. Añadir Cuentas

1. Renombra el archivo descargado a: `your-email@gmail.com.json`
2. Colócalo en: `/path/to/your/project\Proyectos\RAG\gmail_credentials\`

Ejemplo:
```
gmail_credentials/
├── your-email@gmail.com.json
├── account1@gmail.com.json
└── account2@gmail.com.json
```

### 3. Primera Autenticación

Al ejecutar la limpieza por primera vez:
1. Se abrirá un navegador automáticamente
2. Inicia sesión en tu cuenta de Google
3. Concede permisos a la aplicación
4. El token se guardará automáticamente en `gmail_tokens/`

---

## ⚙️ Settings Disponibles

| Setting | Descripción | Por Defecto |
|---------|-------------|-------------|
| **Clean Spam** | Eliminar emails de spam | ✅ Habilitado |
| **Clean Trash** | Vaciar papelera | ✅ Habilitado |
| **Delete Promotions** | Eliminar promociones (categoría Gmail) | ❌ Deshabilitado |
| **Days Old** | Solo eliminar emails más antiguos de X días (0 = todos) | 0 |

---

## 📁 Estructura de Archivos

```
RAG/
├── jarvis/
│   └── tools/
│       └── builtin/
│           └── gmail_cleaner_tool.py  # Herramienta backend
├── gmail_credentials/                  # Credenciales OAuth (gitignored)
│   ├── README.md
│   └── your-email@gmail.com.json
├── gmail_tokens/                       # Tokens autenticación (gitignored)
│   └── your-email@gmail.com.pickle
├── ui_gmail_cleaner.py                # Widget GUI
└── app_desktop_full.py                # App principal (pestaña añadida)
```

---

## 🔒 Seguridad

- ✅ **OAuth 2.0** - Autenticación estándar de Google
- ✅ **Almacenamiento local** - Credenciales solo en tu máquina
- ✅ **Gitignored** - Credenciales y tokens no se suben a git
- ✅ **Permisos mínimos** - Solo scope `https://mail.google.com/`
- ✅ **Sin telemetría** - Tus datos quedan en tu dispositivo

---

## 🐛 Troubleshooting

### "No accounts configured"
- Verifica que los archivos `.json` estén en `gmail_credentials/`
- Nombre correcto: `email@gmail.com.json`
- Click en "🔄 Refresh Accounts"

### "Authentication failed"
- Elimina el token: `gmail_tokens/email@gmail.com.pickle`
- Vuelve a autenticar en la próxima ejecución

### "Permission denied"
- Gmail API debe estar habilitada en Google Cloud Console
- Añade tu email a "test users" si la app está en modo testing

---

## 🔄 Migración desde GmailCleaner Standalone

Si ya usabas el proyecto GmailCleaner independiente:

1. **Credenciales ya copiadas** ✅
   - Las credenciales de `GmailCleaner/credentials/` ya están en `RAG/gmail_credentials/`
   - Los tokens también fueron copiados

2. **Mismas funcionalidades**
   - Todo lo que hacías en GmailCleaner ahora está en RAG
   - Interfaz mejorada y más integrada

3. **Proyecto standalone sigue funcional**
   - Puedes seguir usando `GmailCleaner/gmail_cleaner.py` si lo prefieres
   - Son independientes entre sí

---

## 📊 Logs

Toda la actividad se muestra en el **Activity Log** de la GUI:
- Cuentas procesadas
- Emails eliminados por categoría (spam/trash/promotions)
- Errores y advertencias
- Total de emails eliminados

---

## 🎯 Próximas Mejoras (Futuro)

- [ ] Descarga masiva de adjuntos/fotos → ZIP
- [ ] Filtros personalizados avanzados
- [ ] Programación automática (cron/scheduler)
- [ ] Estadísticas detalladas por cuenta
- [ ] Exportar logs a archivo

---

**¡Gmail Cleaner está listo para usar en RAG Desktop!** 🚀

Para cualquier duda, revisa:
- `gmail_credentials/README.md` - Instrucciones de credenciales
- `jarvis/tools/builtin/gmail_cleaner_tool.py` - Código backend
- `ui_gmail_cleaner.py` - Código GUI
