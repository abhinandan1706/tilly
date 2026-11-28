# Start the app with Gemini 3.1 Flash Lite answering everything.
#
# The key is typed here, hidden, and kept only in this terminal window's memory.
# It is never written to a file, never shown, and is gone when the window closes.
#
#   .\scripts\run_with_gemini.ps1               ask for the key, start the app on port 8000
#   .\scripts\run_with_gemini.ps1 -Bench        first time Gemini at each thinking level
#   .\scripts\run_with_gemini.ps1 -Test         first test Gemini on the 50 store questions
#   (both switches can be used together; the app starts afterwards either way)
#
# If PowerShell refuses to run scripts:  powershell -ExecutionPolicy Bypass -File .\scripts\run_with_gemini.ps1
param([switch]$Bench, [switch]$Test)

$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

$secure = Read-Host "Paste your Gemini API key and press Enter (it is hidden and not saved)" -AsSecureString
$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try { $env:GEMINI_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr) }
finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
if (-not $env:GEMINI_API_KEY) { Write-Host "No key given, stopping."; exit 1 }

# The test scripts wait for a free slot under our per-minute cap instead of skipping calls.
if ($Bench -or $Test) { $env:CLOUD_AI_LIMIT_WAIT = "65" }
if ($Bench) {
    Write-Host "`nTiming Gemini at each thinking level..."
    .venv\Scripts\python scripts\bench_gemini.py
}
if ($Test) {
    Write-Host "`nTesting Gemini on the store's test questions..."
    .venv\Scripts\python scripts\eval_shop.py --with-ai --max 50
}

Remove-Item Env:CLOUD_AI_LIMIT_WAIT -ErrorAction SilentlyContinue
Write-Host "`nStarting the app at http://127.0.0.1:8000 with Gemini answering everything. Ctrl+C stops it."
.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
