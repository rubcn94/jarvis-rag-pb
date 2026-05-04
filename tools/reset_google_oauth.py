"""Reset Google OAuth token to request new scopes."""

import logging
from pathlib import Path

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

TOKEN_FILE = Path.home() / '.jarvis' / 'tokens' / 'google_auto_token.pickle'

if TOKEN_FILE.exists():
    TOKEN_FILE.unlink()
    print(f"Token eliminado: {TOKEN_FILE}")
    print("\nAhora haz clic en 'Conectar Google' de nuevo en la app.")
    print("Se te pedirá autorizar con los nuevos permisos (gmail.modify).")
else:
    print(f"No existe token en: {TOKEN_FILE}")
