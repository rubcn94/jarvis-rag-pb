"""Test directo de Google Photos API."""
import sys
import pickle
from pathlib import Path
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

# Fix console encoding
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# Scopes - usando el scope NO restrictivo (sin .readonly)
SCOPES = ['https://www.googleapis.com/auth/photoslibrary']

# Paths
BASE_DIR = Path(__file__).parent
CREDS_FILE = BASE_DIR / 'config' / 'gdrive_credentials.json'
TOKEN_FILE = BASE_DIR / 'gdrive_tokens' / 'test.pickle'

def main():
    print("🔍 Test de Google Photos API\n")

    # 1. Check credentials file
    if not CREDS_FILE.exists():
        print(f"❌ Credenciales no encontradas: {CREDS_FILE}")
        return
    print(f"✅ Credenciales encontradas: {CREDS_FILE}")

    # 2. Authenticate
    creds = None
    if TOKEN_FILE.exists():
        print(f"📂 Token existente encontrado, cargando...")
        with open(TOKEN_FILE, 'rb') as token:
            creds = pickle.load(token)

    if not creds or not creds.valid:
        print(f"🔐 Iniciando OAuth flow...")
        flow = InstalledAppFlow.from_client_secrets_file(str(CREDS_FILE), SCOPES)
        creds = flow.run_local_server(port=0, prompt='consent')

        # Save token
        TOKEN_FILE.parent.mkdir(exist_ok=True)
        with open(TOKEN_FILE, 'wb') as token:
            pickle.dump(creds, token)
        print(f"✅ Token guardado en: {TOKEN_FILE}")

    print(f"\n📋 Token info:")
    print(f"   Scopes: {creds.scopes}")
    print(f"   Valid: {creds.valid}")
    print(f"   Expired: {creds.expired}")

    # 3. Build service
    print(f"\n🔨 Construyendo servicio Google Photos...")
    service = build('photoslibrary', 'v1', credentials=creds, static_discovery=False)
    print(f"✅ Servicio creado")

    # 4. List albums (simpler than mediaItems)
    print(f"\n📸 Listando álbumes...")
    try:
        albums_result = service.albums().list(pageSize=10).execute()
        albums = albums_result.get('albums', [])
        print(f"✅ Álbumes encontrados: {len(albums)}")
        for album in albums[:5]:
            print(f"   - {album.get('title')} ({album.get('mediaItemsCount', 0)} items)")
    except Exception as e:
        print(f"❌ Error listando álbumes: {e}")

    # 5. List media items
    print(f"\n🖼️ Listando fotos (primeras 10)...")
    try:
        body = {'pageSize': 10}
        results = service.mediaItems().search(body=body).execute()
        items = results.get('mediaItems', [])
        print(f"✅ Fotos encontradas: {len(items)}")

        if items:
            for item in items[:5]:
                print(f"   - {item.get('filename')} ({item.get('mimeType')})")
        else:
            print(f"⚠️ No se encontraron fotos en Google Photos")
            print(f"   Verifica que tienes fotos subidas en: https://photos.google.com")
    except Exception as e:
        print(f"❌ Error listando fotos: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
