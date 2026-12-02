$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
Push-Location (Join-Path $PSScriptRoot '..')
try {
    python -m pip install -e '.[dev]' 'pyinstaller>=6,<7'
    python -m pytest -q tests/test_capture_selection.py tests/test_windows_audio.py
    python -m PyInstaller --noconfirm --windowed --name SubAI `
        --collect-all faster_whisper --collect-all ctranslate2 `
        --collect-data silero_vad --collect-all onnxruntime `
        packaging/windows_launcher.py

    $compiler = Get-Command ISCC.exe -ErrorAction SilentlyContinue
    $compilerPath = if ($compiler) { $compiler.Source } else {
        Join-Path ${env:ProgramFiles(x86)} 'Inno Setup 6\ISCC.exe'
    }
    & $compilerPath packaging/windows_installer.iss
} finally {
    Pop-Location
}
