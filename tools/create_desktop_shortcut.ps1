# ========================================
#   JARVIS - Universal Desktop Shortcut Creator
#   Works on any Windows PC
# ========================================

# Get current script directory (where RAG project is)
$ProjectPath = $PSScriptRoot

# Get Desktop path (universal, works for any user)
$DesktopPath = [Environment]::GetFolderPath("Desktop")

# Shortcut path
$ShortcutPath = Join-Path $DesktopPath "JARVIS Assistant.lnk"

# Create WScript Shell COM object
$WScriptShell = New-Object -ComObject WScript.Shell
$Shortcut = $WScriptShell.CreateShortcut($ShortcutPath)

# Configure shortcut
$Shortcut.TargetPath = Join-Path $ProjectPath "JARVIS_START.bat"
$Shortcut.WorkingDirectory = $ProjectPath
$Shortcut.Description = "JARVIS AI Assistant - Desktop GUI"

# Try to set icon (optional, won't fail if icon missing)
$IconPath = Join-Path $ProjectPath "jarvis_icon.ico"
if (Test-Path $IconPath) {
    $Shortcut.IconLocation = $IconPath
}

# Save shortcut
$Shortcut.Save()

# Success message
Write-Host "========================================" -ForegroundColor Green
Write-Host "  Acceso directo creado exitosamente" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green
Write-Host ""
Write-Host "Ubicacion: $ShortcutPath" -ForegroundColor Cyan
Write-Host ""
Write-Host "Ahora puedes ejecutar JARVIS desde tu escritorio" -ForegroundColor Yellow
Write-Host ""
