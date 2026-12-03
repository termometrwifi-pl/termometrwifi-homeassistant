<#
.SYNOPSIS
  Kopiuje integrację TermometrWifi prosto do katalogu `config` Home Assistant (bez git/HACS).

.DESCRIPTION
  Kopiuje custom_components\termometrwifi do `config`. Opcjonalnie restartuje HA przez REST API (długotrwały token).

.EXAMPLE
  $env:TWIFI_HA_CONFIG = "\\homeassistant\config"
  .\scripts\deploy.ps1

  $env:TWIFI_HA_URL   = "http://homeassistant.local:8123"
  $env:TWIFI_HA_TOKEN = "eyJ..."
  .\scripts\deploy.ps1 -Restart

.PARAMETER Target
  Ścieżka do katalogu `config` HA (nadpisuje $env:TWIFI_HA_CONFIG).
.PARAMETER Restart
  Restart HA przez REST API po skopiowaniu.
#>
param(
  [string]$Target = $env:TWIFI_HA_CONFIG,
  [switch]$Restart,
  [string]$HaUrl = $env:TWIFI_HA_URL,
  [string]$HaToken = $env:TWIFI_HA_TOKEN
)

$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
$srcInt = Join-Path $repo "custom_components\termometrwifi"

if (-not $Target) {
  Write-Host "Brak ścieżki HA. Ustaw `$env:TWIFI_HA_CONFIG (np. \\homeassistant\config) albo użyj -Target." -ForegroundColor Red
  exit 1
}
if (-not (Test-Path $srcInt)) { Write-Host "Brak źródła: $srcInt" -ForegroundColor Red; exit 1 }
if (-not (Test-Path $Target)) { Write-Host "Katalog docelowy niedostępny: $Target" -ForegroundColor Red; exit 1 }

$dstInt = Join-Path $Target "custom_components\termometrwifi"
Write-Host "Kopiuję: $srcInt  ->  $dstInt"
# /MIR odtwarza katalog (usuwa skasowane pliki); bez cache i skompilowanych plików.
robocopy $srcInt $dstInt /MIR /XD __pycache__ /XF *.pyc *.pyo | Out-Null
if ($LASTEXITCODE -ge 8) { Write-Host "Błąd robocopy (kod $LASTEXITCODE)" -ForegroundColor Red; exit 1 }
Write-Host "  integracja skopiowana." -ForegroundColor Green

if ($Restart) {
  if (-not $HaUrl -or -not $HaToken) {
    Write-Host "Bez restartu: ustaw `$env:TWIFI_HA_URL i `$env:TWIFI_HA_TOKEN." -ForegroundColor Yellow
  } else {
    Write-Host "Restart HA przez REST API..."
    $headers = @{ Authorization = "Bearer $HaToken" }
    Invoke-RestMethod -Method Post -Uri "$($HaUrl.TrimEnd('/'))/api/services/homeassistant/restart" -Headers $headers | Out-Null
    Write-Host "  restart zlecony." -ForegroundColor Green
  }
}

Write-Host "Gotowe. Zmiany w .py wymagają restartu Home Assistant." -ForegroundColor Cyan
