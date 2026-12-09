<#
.SYNOPSIS
  Deja Valor en Salud · Retina corriendo como servicio en un servidor Windows: arranca solo con el equipo y se reinicia si falla.

.DESCRIPTION
  Requiere PowerShell como administrador y una instalación previa con INSTALAR.bat (carpeta <Destino>\venv y <Destino>\app).
  Usa el Programador de tareas de Windows (no necesita software adicional):
    - tarea «ValorSalud» al iniciar el equipo, con una cuenta de servicio sin privilegios;
    - la aplicación escucha solo en 127.0.0.1:<Puerto>: los usuarios entran por el proxy inverso (IIS) con HTTPS;
    - con -EnRed escucha en toda la red y abre el puerto en el firewall (sin HTTPS: solo para pruebas internas).

.EXAMPLE
  .\instalar_servicio.ps1 -Destino C:\ValorSalud -Cuenta "DOMINIO\svc_valorsalud"
  .\instalar_servicio.ps1 -Destino C:\ValorSalud -Quitar
#>
param(
    [string]$Destino = "C:\ValorSalud",
    [int]$Puerto = 8501,
    [string]$Cuenta = "",
    [switch]$EnRed,
    [switch]$Quitar
)
$ErrorActionPreference = "Stop"
$tarea = "ValorSalud"
$esAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $esAdmin) { throw "Abra PowerShell como administrador para registrar el servicio." }

if ($Quitar) {
    Stop-ScheduledTask -TaskName $tarea -ErrorAction SilentlyContinue
    Unregister-ScheduledTask -TaskName $tarea -Confirm:$false -ErrorAction SilentlyContinue
    Remove-NetFirewallRule -DisplayName "Valor en Salud ($Puerto)" -ErrorAction SilentlyContinue
    Write-Host "Servicio «$tarea» retirado."
    exit 0
}

$python = Join-Path $Destino "venv\Scripts\python.exe"
$app = Join-Path $Destino "app"
if (-not (Test-Path $python)) { throw "No encuentro $python. Instale primero con INSTALAR.bat -Destino $Destino." }
$direccion = "127.0.0.1"
if ($EnRed) { $direccion = "0.0.0.0" }

$accion = New-ScheduledTaskAction -Execute $python -WorkingDirectory $app `
    -Argument "-m streamlit run dashboard\app.py --server.address $direccion --server.port $Puerto --server.headless true"
$disparador = New-ScheduledTaskTrigger -AtStartup
$ajustes = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable `
    -RestartCount 5 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit ([TimeSpan]::Zero)

if ($Cuenta) {
    $cred = Get-Credential -UserName $Cuenta -Message "Clave de la cuenta de servicio $Cuenta"
    Register-ScheduledTask -TaskName $tarea -Action $accion -Trigger $disparador -Settings $ajustes `
        -User $cred.UserName -Password $cred.GetNetworkCredential().Password -RunLevel Limited -Force | Out-Null
    Write-Host "Recuerde dar a $Cuenta permiso de lectura en $Destino y de lectura y escritura en la carpeta de datos (VLM_DATA_ROOT)."
} else {
    Write-Warning "Sin -Cuenta la tarea corre como SYSTEM. Para producción use una cuenta de servicio sin privilegios."
    $principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Limited
    Register-ScheduledTask -TaskName $tarea -Action $accion -Trigger $disparador -Settings $ajustes -Principal $principal -Force | Out-Null
}

if ($EnRed) {
    New-NetFirewallRule -DisplayName "Valor en Salud ($Puerto)" -Direction Inbound -Protocol TCP -LocalPort $Puerto -Action Allow -Profile Domain,Private | Out-Null
    Write-Warning "La aplicación queda expuesta en la red sin HTTPS. Para producción, deje 127.0.0.1 y publique con IIS (servidor\iis-web.config)."
}

Start-ScheduledTask -TaskName $tarea
Write-Host "Esperando a que la aplicación responda…"
$ok = $false
for ($i = 0; $i -lt 30 -and -not $ok; $i++) {
    Start-Sleep -Seconds 2
    try { $ok = ((Invoke-WebRequest "http://127.0.0.1:$Puerto/_stcore/health" -UseBasicParsing -TimeoutSec 3).Content -match "ok") } catch { }
}
if ($ok) {
    Write-Host "Servicio «$tarea» activo en http://${direccion}:$Puerto (arranca con el equipo)." -ForegroundColor Green
} else {
    Write-Warning "La aplicación no respondió en 60 s. Revise la tarea «$tarea» en el Programador de tareas (historial y último resultado)."
}
