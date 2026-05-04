# JARVIS Security System

Sistema de seguridad integral para JARVIS que controla el acceso a archivos y operaciones del sistema.

## Componentes

### 1. SecurityManager
Gestiona permisos y valida accesos a archivos y directorios.

**Características:**
- Control de acceso basado en patrones (deny list + allow list)
- 4 niveles de permisos (SAFE, NORMAL, ELEVATED, ADMIN)
- 6 tipos de operaciones (READ, SEARCH, EXECUTE, WRITE, DELETE, SYSTEM)
- Registro de auditoría integrado
- Validación de tamaños de archivo

**Uso básico:**
```python
from jarvis.security import SecurityManager, Permission, PermissionLevel

# Crear SecurityManager
sm = SecurityManager(
    permission_level=PermissionLevel.NORMAL,
    use_persistent_audit=True
)

# Verificar acceso
allowed, reason = sm.is_allowed("/path/to/your/project/Documents/file.txt", Permission.READ)

if allowed:
    # Realizar operación
    pass
else:
    print(f"Access denied: {reason}")
```

### 2. AuditLogger
Sistema de auditoría persistente basado en SQLite.

**Características:**
- Almacenamiento persistente en base de datos
- Múltiples tipos de eventos (FILE_ACCESS, FILE_WRITE, SEARCH_QUERY, etc.)
- Filtrado y búsqueda de eventos
- Exportación a JSON
- Estadísticas de seguridad
- Limpieza automática de logs antiguos

**Uso básico:**
```python
from jarvis.security import AuditLogger, EventType

# Crear AuditLogger
audit = AuditLogger()

# Registrar evento permitido
audit.log_allowed(
    event_type=EventType.FILE_ACCESS,
    path="/path/to/your/project/Documents/file.txt",
    operation="READ"
)

# Registrar evento denegado
audit.log_denied(
    event_type=EventType.FILE_WRITE,
    path="C:/Windows/System32/file.sys",
    operation="WRITE",
    reason="Insufficient permissions"
)

# Obtener eventos recientes
events = audit.get_recent_events(limit=100)

# Obtener solo eventos denegados
denied_events = audit.get_denied_events()

# Obtener estadísticas
stats = audit.get_stats()
print(f"Total events: {stats['total_events']}")
print(f"Last 24h: {stats['last_24h']}")

# Exportar a JSON
audit.export_to_json("audit_log.json", days=7)
```

### 3. SecurityValidator (Legacy)
Validador de comandos legacy, ahora integrado en el módulo security.

## Configuración

### deny_list.yaml
Define patrones de archivos/carpetas que **NUNCA** deben ser accesibles.

**Categorías principales:**
- `credentials`: Passwords, API keys, SSH keys, tokens
- `browsers`: Cookies, historial, passwords guardados
- `app_tokens`: Tokens de aplicaciones (GitHub, NPM, Docker)
- `databases`: Bases de datos sensibles
- `os_critical`: Archivos críticos del sistema operativo
- `system_cache`: Cachés y archivos temporales
- `personal`: Carpetas privadas marcadas por el usuario
- `dependencies`: node_modules, venv, __pycache__
- `temp_files`: Archivos temporales y backups
- `system_logs`: Logs del sistema
- `virtualization`: Imágenes de VMs
- `multimedia`: Archivos multimedia grandes (opcional)

**Configuración:**
```yaml
credentials:
  description: "Archivos que contienen credenciales"
  risk_level: "CRITICAL"
  enabled: true
  patterns:
    - "**/*password*"
    - "**/.ssh/**"
    - "**/.env"
```

**Whitelist override:**
```yaml
config:
  whitelist_override:
    - "**/credentials.example.json"
    - "**/*.env.example"
```

### allow_list.yaml
Define qué carpetas se pueden indexar y buscar.

**Secciones principales:**

#### 1. indexed_paths
Rutas que se indexan con embeddings vectoriales (búsqueda semántica).

```yaml
indexed_paths:
  projects:
    - path: "/path/to/your/project/Proyectos"
      recursive: true
      max_depth: 10
      priority: "HIGH"
```

#### 2. searchable_paths
Rutas accesibles para búsqueda rápida (metadata + content).

```yaml
searchable_paths:
  full_access:
    - path: "/path/to/your/project/**"
      methods: ["metadata", "content"]
```

#### 3. indexable_types
Tipos de archivos que se pueden indexar.

```yaml
indexable_types:
  documents:
    extensions: [".txt", ".md", ".pdf", ".docx"]
    max_size_mb: 50
    enabled: true

  code:
    extensions: [".py", ".js", ".ts", ".java"]
    max_size_mb: 10
    enabled: true
```

## Niveles de Permisos

### PermissionLevel.SAFE (Nivel 1)
- Solo lectura y búsqueda
- Ideal para: Exploración inicial, auditorías
- Operaciones permitidas: READ, SEARCH

### PermissionLevel.NORMAL (Nivel 2)
- Lectura, búsqueda y ejecución
- Ideal para: Uso diario normal
- Operaciones permitidas: READ, SEARCH, EXECUTE

### PermissionLevel.ELEVATED (Nivel 3)
- + Modificación y creación de archivos
- Ideal para: Desarrollo, edición de documentos
- Operaciones permitidas: READ, SEARCH, EXECUTE, WRITE
- Requiere confirmación para: WRITE

### PermissionLevel.ADMIN (Nivel 4)
- Acceso completo (respetando deny list)
- Ideal para: Administración del sistema
- Operaciones permitidas: TODAS
- Requiere confirmación para: WRITE, DELETE, SYSTEM

## Tipos de Operaciones

| Operación | Descripción | Nivel mínimo |
|-----------|-------------|--------------|
| READ | Leer contenido de archivos | SAFE |
| SEARCH | Buscar archivos (metadata) | SAFE |
| EXECUTE | Abrir/ejecutar archivos | NORMAL |
| WRITE | Modificar/crear archivos | ELEVATED |
| DELETE | Eliminar archivos | ADMIN |
| SYSTEM | Operaciones del sistema | ADMIN |

## Ejemplos de Uso

### Ejemplo 1: Verificación básica de acceso
```python
from jarvis.security import SecurityManager, Permission

sm = SecurityManager()

# Intentar leer un documento
allowed, reason = sm.is_allowed(
    "/path/to/your/project/Documents/report.pdf",
    Permission.READ
)

if allowed:
    with open("/path/to/your/project/Documents/report.pdf", "rb") as f:
        content = f.read()
else:
    print(f"Cannot read file: {reason}")
```

### Ejemplo 2: Obtener tipos de archivos indexables
```python
from jarvis.security import SecurityManager

sm = SecurityManager()

# Obtener extensiones permitidas
file_types = sm.get_indexable_file_types()
print(f"Indexable types: {file_types}")
# Output: ['.txt', '.md', '.pdf', '.py', '.js', ...]

# Verificar si un archivo es muy grande
from pathlib import Path
path = Path("/path/to/your/project/Documents/large_file.pdf")
is_too_large = sm.is_file_too_large(path, category="documents")
```

### Ejemplo 3: Auditoría de accesos denegados
```python
from jarvis.security import SecurityManager

sm = SecurityManager()

# Realizar operaciones
sm.is_allowed("/path/to/your/project/.ssh/id_rsa", Permission.READ)
sm.is_allowed("C:/Windows/System32/config/SAM", Permission.READ)
sm.is_allowed("/path/to/your/project/Documents/file.txt", Permission.READ)

# Obtener estadísticas
stats = sm.get_stats()
print(f"Total operations: {stats['total_operations']}")
print(f"Denied: {stats['denied']}")

# Exportar log de auditoría
sm.export_audit_log("security_audit.json")
```

### Ejemplo 4: Integración completa con auditoría persistente
```python
from jarvis.security import SecurityManager, AuditLogger, Permission, PermissionLevel

# Crear SecurityManager con auditoría persistente
sm = SecurityManager(
    permission_level=PermissionLevel.ELEVATED,
    use_persistent_audit=True
)

# Realizar operaciones
paths = [
    "/path/to/your/project/Documents/file.txt",
    "/path/to/your/project/.ssh/id_rsa",
    "/path/to/your/project/Proyectos/RAG/README.md",
    "C:/Windows/System32/cmd.exe"
]

for path in paths:
    allowed, reason = sm.is_allowed(path, Permission.READ)
    print(f"{path}: {'ALLOWED' if allowed else 'DENIED'}")
    if reason:
        print(f"  Reason: {reason}")

# Ver estadísticas de la base de datos de auditoría
if sm.audit_logger:
    stats = sm.audit_logger.get_stats()
    print(f"\nAudit Statistics:")
    print(f"  Total events: {stats['total_events']}")
    print(f"  Last 24h: {stats['last_24h']}")
    print(f"  By result: {stats['by_result']}")

    # Obtener eventos denegados
    denied = sm.audit_logger.get_denied_events(limit=10)
    print(f"\nRecent denied events: {len(denied)}")
    for event in denied[:3]:
        print(f"  - {event['path']}: {event['reason']}")
```

## Testing

Ejecutar tests de seguridad:

```bash
# Con pytest (si está instalado)
pytest tests/test_security.py -v

# Sin pytest (script standalone)
python tests/run_security_tests.py
```

Los tests verifican:
- ✅ Deny list (credentials, browsers, system files)
- ✅ Allow list (indexed paths)
- ✅ Niveles de permisos (SAFE, NORMAL, ELEVATED, ADMIN)
- ✅ AuditLogger (logging, estadísticas, exportación)
- ✅ Integración SecurityManager + AuditLogger

## Archivos del Sistema

```
jarvis/security/
├── __init__.py              # Exportaciones del módulo
├── security_manager.py      # Gestor principal de seguridad
├── audit_logger.py          # Sistema de auditoría
├── validator.py             # Validador legacy de comandos
├── deny_list.yaml           # Patrones bloqueados
├── allow_list.yaml          # Rutas permitidas
├── audit_log.db             # Base de datos de auditoría (generada)
└── README.md                # Esta documentación
```

## Mejores Prácticas

### 1. Usar el nivel de permisos adecuado
```python
# Para lectura/exploración → SAFE
sm = SecurityManager(permission_level=PermissionLevel.SAFE)

# Para uso normal → NORMAL
sm = SecurityManager(permission_level=PermissionLevel.NORMAL)

# Para desarrollo → ELEVATED
sm = SecurityManager(permission_level=PermissionLevel.ELEVATED)

# Para administración → ADMIN (con precaución)
sm = SecurityManager(permission_level=PermissionLevel.ADMIN)
```

### 2. Siempre verificar acceso antes de operar
```python
# MAL: Acceso directo
with open(path, 'r') as f:
    content = f.read()

# BIEN: Verificar primero
allowed, reason = sm.is_allowed(path, Permission.READ)
if allowed:
    with open(path, 'r') as f:
        content = f.read()
else:
    logger.warning(f"Access denied to {path}: {reason}")
```

### 3. Activar auditoría persistente en producción
```python
# Para desarrollo (más rápido)
sm = SecurityManager(use_persistent_audit=False)

# Para producción (trazabilidad)
sm = SecurityManager(use_persistent_audit=True)
```

### 4. Revisar periódicamente los logs de auditoría
```python
audit = AuditLogger()

# Ver eventos sospechosos
denied_events = audit.get_denied_events(limit=50)
for event in denied_events:
    if event['event_type'] == 'permission_denied':
        print(f"Suspicious: {event['path']} - {event['reason']}")

# Limpiar logs antiguos (cada 90 días)
deleted = audit.clear_old_logs(days=90)
print(f"Cleaned {deleted} old entries")
```

### 5. Personalizar deny/allow lists
```yaml
# deny_list.yaml - Añadir carpetas privadas
personal:
  patterns:
    - "**/MiCarpetaPrivada/**"
    - "**/Documentos Sensibles/**"

# allow_list.yaml - Añadir proyectos propios
indexed_paths:
  custom_projects:
    - path: "D:/MisProyectos"
      recursive: true
      priority: "HIGH"
```

## Troubleshooting

### Problema: "Access denied" para archivo legítimo
**Solución:** Verificar si el patrón está en deny_list.yaml y añadirlo a whitelist_override si es necesario.

```yaml
config:
  whitelist_override:
    - "**/my_legitimate_file.txt"
```

### Problema: Archivo no se indexa
**Solución:** Verificar que la ruta esté en `indexed_paths` de allow_list.yaml y que la extensión esté en `indexable_types`.

### Problema: Base de datos de auditoría crece mucho
**Solución:** Ejecutar limpieza periódica.

```python
audit = AuditLogger()
deleted = audit.clear_old_logs(days=30)  # Mantener solo últimos 30 días
```

### Problema: Tests fallan con "charmap codec error"
**Solución:** Los tests ya están configurados para Windows (usando [OK] en lugar de ✓). Si aún falla, verificar la codificación de la consola.

## Roadmap Futuro

- [ ] Integración con RAG pipeline para indexación segura
- [ ] API REST para gestión de permisos
- [ ] Dashboard web para visualización de auditoría
- [ ] Notificaciones en tiempo real de accesos sospechosos
- [ ] Machine learning para detectar patrones anómalos
- [ ] Roles y usuarios múltiples
- [ ] Cifrado de audit logs sensibles
- [ ] Integración con Windows Security Center

## Soporte

Para más información, consultar:
- `JARVIS_FULL_SYSTEM_PROPOSAL.md` - Propuesta arquitectónica completa
- `tests/run_security_tests.py` - Ejemplos de uso en tests
- `jarvis/security/*.py` - Código fuente con docstrings
