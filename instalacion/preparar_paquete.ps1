<#
.SYNOPSIS
  Arma el paquete de instalación sin que haga falta tener Python: si no está, lo instala solo (winget o python.org)
  para este usuario. Lo llama «Armar paquete.bat» (raíz del proyecto). Necesita internet.
#>
param([string]$Salida = "", [switch]$SinPython)
$ErrorActionPreference = "Stop"
$Host.UI.RawUI.WindowTitle = "Valor en Salud - Armar paquete"
. (Join-Path $PSScriptRoot "python_windows.ps1")
$repo = Split-Path -Parent $PSScriptRoot
if (-not $Salida) { $Salida = Join-Path $repo ("paquete_ValorSalud_" + (Get-Date -Format "yyyyMMdd")) }

Write-Host "Armar el paquete de instalación de Valor en Salud · Retina" -ForegroundColor Green
Write-Host "  Proyecto: $repo"
Write-Host "  Paquete:  $Salida"
Write-Host ""
Write-Host "[1/2] Python para armar el paquete"
$py = Obtener-Python -DirDestino (Join-Path $env:LOCALAPPDATA "ValorSalud-herramientas\python311")
Write-Host "  Python $(Version-Python $py.Exe $py.Extra) listo."
Write-Host ""
Write-Host "[2/2] Descargando y armando (5-10 minutos según la conexión)"
$argumentos = @((Join-Path $PSScriptRoot "preparar_paquete.py"), "--salida", $Salida)
if ($SinPython) { $argumentos += "--sin-python" }
& $py.Exe @($py.Extra) @argumentos
if ($LASTEXITCODE -ne 0) { throw "No se pudo armar el paquete (revise los mensajes de arriba)." }
Write-Host ""
Write-Host "Listo. Abra la carpeta y haga doble clic en «Instalar en este PC» o «Instalar en servidor»:" -ForegroundColor Green
Write-Host "  $Salida"
Start-Process explorer.exe $Salida
