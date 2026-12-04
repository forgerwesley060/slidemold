param([string]$InnoCompiler = '')
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Push-Location $projectRoot
try {
    python -m PyInstaller packaging/SlideMold.spec --noconfirm --clean --log-level WARN
    if ($LASTEXITCODE -ne 0) { throw 'Application build failed.' }
    Copy-Item -LiteralPath @('README.md', 'PRIVACY.md') -Destination dist/SlideMold -Force
    if (-not $InnoCompiler) {
        $candidates = @(
            "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
            "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
        )
        $InnoCompiler = $candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    }
    if (-not $InnoCompiler) { throw 'Install Inno Setup 6 or pass -InnoCompiler with the ISCC.exe path.' }
    & $InnoCompiler /Qp packaging/installer.iss
    if ($LASTEXITCODE -ne 0) { throw 'Installer build failed.' }
    Compress-Archive -LiteralPath dist/SlideMold -DestinationPath release/SlideMold-1.0.0-Portable-x64.zip -Force
    $artifacts = Get-ChildItem release -File | Where-Object { $_.Extension -in '.exe', '.zip' }
    $artifacts | ForEach-Object {
        $hash = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
        "$hash  $($_.Name)"
    } | Set-Content -LiteralPath release/SHA256SUMS.txt -Encoding ascii
} finally {
    Pop-Location
}
