# Expõe o servidor local via Cloudflare Tunnel e mostra a URL do webhook do WhatsApp.
# Pré-requisito: cloudflared instalado (winget install Cloudflare.cloudflared) e servidor rodando na porta 8000.
if (-not (Get-Command cloudflared -ErrorAction SilentlyContinue)) {
    Write-Host "cloudflared não encontrado. Instale com: winget install Cloudflare.cloudflared" -ForegroundColor Red
    exit 1
}
Write-Host "Abrindo túnel para http://localhost:8000 ..." -ForegroundColor Cyan
& cloudflared tunnel --url http://localhost:8000 2>&1 | ForEach-Object {
    $_
    if ($_ -match "https://[a-z0-9-]+\.trycloudflare\.com") {
        Write-Host ""
        Write-Host "URL do webhook (cole na Meta):  $($Matches[0])/webhook/whatsapp" -ForegroundColor Green
        Write-Host "Token de verificação: o valor de WHATSAPP_VERIFY_TOKEN" -ForegroundColor Green
        Write-Host ""
    }
}
