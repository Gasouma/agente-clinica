# Configura todas as chaves do agente de uma vez e publica o demo no Hugging Face.
# O que você digitar aqui não aparece na tela e não é mostrado a ninguém:
# vai para o arquivo .env (local, fora do git) e para os secrets do Space.
$ErrorActionPreference = 'Stop'
$raiz = Split-Path $PSScriptRoot -Parent
$py = Join-Path $raiz '.venv\Scripts\python.exe'
$hf = Join-Path $raiz '.venv\Scripts\hf.exe'

function Read-Segredo([string]$rotulo) {
    $s = Read-Host $rotulo -AsSecureString
    $p = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($s)
    try { return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($p).Trim() }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($p) }
}

Write-Host ''
Write-Host '=== 1/3 Hugging Face ===' -ForegroundColor Cyan
Write-Host 'Cole o token "Write" do Hugging Face quando pedir. Na pergunta sobre git credential, responda n.'
& $hf auth login
if ($LASTEXITCODE -ne 0) { throw 'Login no Hugging Face falhou.' }

Write-Host ''
Write-Host '=== 2/3 Gemini ===' -ForegroundColor Cyan
$gemini = Read-Segredo 'Cole a chave do Gemini (Google AI Studio)'

Write-Host ''
Write-Host '=== 3/3 WhatsApp (Meta) - aperte Enter nos tres para pular ===' -ForegroundColor Cyan
$waToken = Read-Segredo 'Token de acesso do WhatsApp'
$waPhone = Read-Host 'Phone number ID (numero de identificacao do telefone)'
$waSecret = Read-Segredo 'App secret (Configuracoes do app > Basico > Chave secreta)'

$verify = -join ((48..57) + (97..122) | Get-Random -Count 24 | ForEach-Object { [char]$_ })
$linhas = @(
    "LLM_PROVIDER=gemini",
    "GEMINI_API_KEY=$gemini",
    "WHATSAPP_VERIFY_TOKEN=$verify",
    "WHATSAPP_TOKEN=$waToken",
    "WHATSAPP_PHONE_NUMBER_ID=$waPhone",
    "WHATSAPP_APP_SECRET=$waSecret"
)
[IO.File]::WriteAllLines((Join-Path $raiz '.env'), $linhas, (New-Object Text.UTF8Encoding $false))
Remove-Variable gemini, waToken, waSecret
Write-Host 'Arquivo .env gravado.' -ForegroundColor Green

Write-Host ''
Write-Host 'Publicando o demo no Hugging Face...' -ForegroundColor Cyan
Push-Location $raiz
try { & $py scripts\publicar_space.py } finally { Pop-Location }

Write-Host ''
Write-Host '=== Ultimo passo no painel da Meta (WhatsApp > Configuracao > Webhook) ===' -ForegroundColor Yellow
Write-Host 'URL de callback: use a linha "Webhook" acima'
Write-Host "Token de verificacao: $verify"
Write-Host 'Depois clique em Verificar e salvar e assine o campo "messages".'
Write-Host ''
Write-Host 'Pronto. Pode fechar esta janela e avisar no chat.' -ForegroundColor Green
