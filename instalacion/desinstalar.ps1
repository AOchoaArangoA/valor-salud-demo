<#
.SYNOPSIS
  Desinstala Valor en Salud · Retina («Desinstalar.bat» en la carpeta de instalación o en el menú Inicio).
  Quita la aplicación, el servicio, la regla del firewall y los accesos. La carpeta de datos se conserva salvo que se
  pida borrarla.
#>
param(
    [string]$Destino = (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)),
    [switch]$SinPreguntas,     # no pregunta (pruebas automáticas); conserva los datos salvo -BorrarDatos
    [switch]$BorrarDatos
)
$ErrorActionPreference = "Stop"
$Destino = (Resolve-Path $Destino).Path
$hayServicio = [bool](Get-ScheduledTask -TaskName "ValorSalud*" -ErrorAction SilentlyContinue)
$esAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if ($hayServicio -and -not $esAdmin) {
    Write-Host "Es una instalación de servidor: se piden permisos de administrador…"
    $extra = ""
    if ($SinPreguntas) { $extra += " -SinPreguntas" }
    if ($BorrarDatos) { $extra += " -BorrarDatos" }
    Start-Process powershell -Verb RunAs -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Destino `"$Destino`"$extra"
    exit 0
}

# carpeta de datos según la configuración
$datos = Join-Path $Destino "datos"
$envFile = Join-Path $Destino "app\.env"
if (Test-Path $envFile) {
    $linea = Get-Content $envFile | Where-Object { $_ -match "^VLM_DATA_ROOT=" } | Select-Object -First 1
    if ($linea) { $datos = $linea.Substring("VLM_DATA_ROOT=".Length).Trim() }
}
Write-Host "Se desinstalará Valor en Salud de $Destino."
Write-Host "La carpeta de datos ($datos) se conserva."
if (-not $SinPreguntas -and (Read-Host "¿Continuar? [s/N]") -notmatch "^[sS]") { Write-Host "Cancelado."; exit 0 }

Get-ScheduledTask -TaskName "ValorSalud*" -ErrorAction SilentlyContinue | ForEach-Object {
    Stop-ScheduledTask -TaskName $_.TaskName -ErrorAction SilentlyContinue
    Unregister-ScheduledTask -TaskName $_.TaskName -Confirm:$false
}
Get-NetFirewallRule -DisplayName "Valor en Salud" -ErrorAction SilentlyContinue | Remove-NetFirewallRule
# detener una ventana del tablero abierta (procesos de Python de esta instalación)
Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" -ErrorAction SilentlyContinue |
    Where-Object { $_.ExecutablePath -and $_.ExecutablePath.StartsWith($Destino, [StringComparison]::OrdinalIgnoreCase) } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

foreach ($carpeta in @([Environment]::GetFolderPath("Desktop"), [Environment]::GetFolderPath("CommonDesktopDirectory"))) {
    Get-ChildItem $carpeta -Filter "Valor en Salud*.lnk" -ErrorAction SilentlyContinue | Remove-Item -Force -ErrorAction SilentlyContinue
}
foreach ($carpeta in @([Environment]::GetFolderPath("Programs"), [Environment]::GetFolderPath("CommonPrograms"))) {
    Remove-Item (Join-Path $carpeta "Valor en Salud") -Recurse -Force -ErrorAction SilentlyContinue
}
foreach ($c in @("app", "venv", "python311", "certificado")) {
    Remove-Item (Join-Path $Destino $c) -Recurse -Force -ErrorAction SilentlyContinue
}
Get-ChildItem $Destino -Filter "*.bat" | Where-Object { $_.Name -ne "Desinstalar.bat" } | Remove-Item -Force
$borrar = $BorrarDatos
if (-not $SinPreguntas) { $borrar = (Read-Host "¿Borrar también la carpeta de datos con los formularios y resultados? [s/N]") -match "^[sS]" }
if ($borrar) {
    Remove-Item $datos -Recurse -Force -ErrorAction SilentlyContinue
    Write-Host "Datos borrados."
}
Write-Host "Valor en Salud quedó desinstalado. Puede borrar la carpeta $Destino."
