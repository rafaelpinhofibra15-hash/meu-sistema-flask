param(
    [string]$PythonPath = "python",
    [int]$Port = 8000
)

$ErrorActionPreference = "Stop"

Write-Host "🚀 Iniciando aplicação Flask (porta $Port)..."
$appProcess = Start-Process -FilePath $PythonPath -ArgumentList "app.py" -WorkingDirectory $PSScriptRoot -PassThru -WindowStyle Hidden

Start-Sleep -Seconds 3

if (-not (Get-Process -Id $appProcess.Id -ErrorAction SilentlyContinue)) {
    throw "O processo da aplicação Flask encerrou inesperadamente. Verifique logs."
}

Write-Host "☁️ Abrindo túnel Cloudflare (cloudflared tunnel --url http://localhost:$Port)..."
$cloudflaredArgs = "tunnel", "--url", "http://localhost:$Port"
$cloudProcess = Start-Process -FilePath "cloudflared" -ArgumentList $cloudflaredArgs -WorkingDirectory $PSScriptRoot -PassThru

Write-Host "✅ Túnel ativo. Pressione Ctrl+C para encerrar."

try {
    Wait-Process -Id $appProcess.Id
}
finally {
    if ($cloudProcess -and (Get-Process -Id $cloudProcess.Id -ErrorAction SilentlyContinue)) {
        Write-Host "Encerrando cloudflared..."
        Stop-Process -Id $cloudProcess.Id -Force
    }

    if ($appProcess -and (Get-Process -Id $appProcess.Id -ErrorAction SilentlyContinue)) {
        Write-Host "Encerrando aplicação Flask..."
        Stop-Process -Id $appProcess.Id -Force
    }
}
