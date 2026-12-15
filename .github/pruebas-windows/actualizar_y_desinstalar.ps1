# Segunda parte de la prueba: reinstalar encima (actualizacion) y desinstalar.
param([Parameter(Mandatory = $true)] [string]$Paquete, [Parameter(Mandatory = $true)] [string]$Resultados)
$ErrorActionPreference = "Continue"
$resumen = Join-Path $Resultados "resumen.txt"
$script:fallas = 0
$destino = "C:\ValorSalud"
$datos = Join-Path $destino "datos"
function Anotar([bool]$ok, [string]$texto) {
    if ($ok) { $l = "OK     $texto" } else { $l = "FALLA  $texto"; $script:fallas++ }
    Write-Host $l
    Add-Content -Path $resumen -Value $l -Encoding UTF8
}
function Esperar-Http([string]$url, [int]$segundos) {
    $fin = (Get-Date).AddSeconds($segundos)
    while ((Get-Date) -lt $fin) {
        try { $r = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 5; if ($r.StatusCode -eq 200) { return $true } } catch { }
        Start-Sleep -Seconds 3
    }
    return $false
}
function Entregas() { @(Get-ChildItem (Join-Path $datos "processed\prueba") -Directory -ErrorAction SilentlyContinue).Count }

# ------------------------------------------------------------------ 7. Actualizacion (mismo instalador otra vez)
$hashEnv = (Get-FileHash "$destino\app\.env").Hash
$entregas = Entregas
Push-Location $Paquete
$s = @("`r`n" | & ".\Instalar en servidor.bat" -SinPreguntas -Formulario "C:\formularios" -Prestador prueba 2>&1 | ForEach-Object { "$_" })
Pop-Location
$s | Out-File (Join-Path $Resultados "5_reinstalar.txt") -Encoding utf8
Anotar ((($s -join "`n") -match "terminada") -and (($s -join "`n") -match "TODO EN ORDEN")) "Reinstalar encima (actualizacion) termina con TODO EN ORDEN"
Anotar ((Get-FileHash "$destino\app\.env").Hash -eq $hashEnv) "La actualizacion conserva la configuracion (.env)"
Anotar ((Entregas) -eq $entregas -and $entregas -ge 1) "La actualizacion conserva los datos cargados ($entregas entrega)"
Anotar (Esperar-Http "http://localhost:8501/_stcore/health" 180) "El tablero vuelve a responder despues de actualizar"
$cap = Join-Path $Resultados "despues_de_actualizar"
New-Item -ItemType Directory -Force -Path $cap | Out-Null
& node C:\pw\captura.js "http://localhost:8501" $cap 2>&1 | Out-Null
Anotar ($LASTEXITCODE -eq 0) "Despues de actualizar, la pagina muestra el tablero (no solo responde)"

# ------------------------------------------------------------------ 8. Desinstalar
$d = @(& powershell -NoProfile -ExecutionPolicy Bypass -File "$destino\app\instalacion\desinstalar.ps1" -Destino $destino -SinPreguntas 2>&1 | ForEach-Object { "$_" })
$d | Out-File (Join-Path $Resultados "6_desinstalar.txt") -Encoding utf8
Start-Sleep -Seconds 5
Anotar ($null -eq (Get-ScheduledTask -TaskName "ValorSalud*" -ErrorAction SilentlyContinue)) "Desinstalar quita las tareas programadas"
Anotar ($null -eq (Get-NetFirewallRule -DisplayName "Valor en Salud" -ErrorAction SilentlyContinue)) "Desinstalar quita la regla del firewall"
Anotar (-not (Esperar-Http "http://localhost:8501/_stcore/health" 5)) "Despues de desinstalar el tablero ya no responde"
Anotar (-not (Test-Path "$destino\app") -and -not (Test-Path "$destino\venv")) "Desinstalar borra la aplicacion"
Anotar ((Entregas) -ge 1) "Desinstalar conserva los datos (C:\ValorSalud\datos)"
exit $script:fallas
