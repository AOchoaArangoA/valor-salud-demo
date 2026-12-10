# Prueba de punta a punta de "Instalar en servidor.bat" en un Windows real (GitHub Actions).
# Instala como lo haria TI, revisa cada punto y deja el informe en <Resultados>\resumen.txt.
param([Parameter(Mandatory = $true)] [string]$Paquete, [Parameter(Mandatory = $true)] [string]$Resultados)
$ErrorActionPreference = "Continue"
$resumen = Join-Path $Resultados "resumen.txt"
$script:fallas = 0
$destino = "C:\ValorSalud"
$fuente = "C:\formularios"
$datos = Join-Path $destino "datos"

function Anotar([bool]$ok, [string]$texto) {
    if ($ok) { $l = "OK     $texto" } else { $l = "FALLA  $texto"; $script:fallas++ }
    Write-Host $l
    Add-Content -Path $resumen -Value $l -Encoding UTF8
}
function Nota([string]$texto) { Write-Host $texto; Add-Content -Path $resumen -Value $texto -Encoding UTF8 }
function Registrar([string]$archivo, [scriptblock]$bloque) {
    $salida = @(& $bloque 2>&1 | ForEach-Object { "$_" })
    $salida | Out-File (Join-Path $Resultados $archivo) -Encoding utf8
    $salida | ForEach-Object { Write-Host $_ }
    return ,$salida
}
function Esperar-Http([string]$url, [int]$segundos) {
    $fin = (Get-Date).AddSeconds($segundos)
    while ((Get-Date) -lt $fin) {
        try { $r = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 5; if ($r.StatusCode -eq 200) { return $true } } catch { }
        Start-Sleep -Seconds 3
    }
    return $false
}
function Esperar-Tarea([string]$nombre, [int]$segundos) {
    $fin = (Get-Date).AddSeconds($segundos)
    Start-Sleep -Seconds 3
    while ((Get-Date) -lt $fin) {
        if ((Get-ScheduledTask -TaskName $nombre).State -ne "Running") { return $true }
        Start-Sleep -Seconds 5
    }
    return $false
}
function Entregas() { @(Get-ChildItem (Join-Path $datos "processed\prueba") -Directory -ErrorAction SilentlyContinue).Count }
function Instalar([string]$archivo) {
    Push-Location $Paquete
    $s = Registrar $archivo { "`r`n" | & ".\Instalar en servidor.bat" -SinPreguntas -Formulario $fuente -Prestador prueba }
    Pop-Location
    return ,$s
}

$os = Get-CimInstance Win32_OperatingSystem
Nota "Equipo de prueba: $($os.Caption) $($os.Version), PowerShell $($PSVersionTable.PSVersion)"
Nota "Python en el PATH antes de instalar: $([bool](Get-Command python -ErrorAction SilentlyContinue)); lanzador py: $([bool](Get-Command py -ErrorAction SilentlyContinue))"
Nota ""

# ------------------------------------------------------------------ 1. Instalacion
New-Item -ItemType Directory -Force -Path $fuente | Out-Null
$t0 = Get-Date
$s = Instalar "2_instalar_servidor.txt"
$min = [math]::Round(((Get-Date) - $t0).TotalMinutes, 1)
$texto = $s -join "`n"
Anotar ($texto -match "terminada") "El instalador termina sin errores ($min min)"
Anotar ($texto -match "TODO EN ORDEN") "La verificacion del instalador dice TODO EN ORDEN"
Anotar (-not ($texto -match "Exception|ERROR:|No se pudo")) "Sin mensajes de error en la salida del instalador"

# ------------------------------------------------------------------ 2. Lo que deja instalado
Anotar (Test-Path "$destino\python311\python.exe") "Python propio instalado desde el paquete en C:\ValorSalud\python311"
$home_ = (Get-Content "$destino\venv\pyvenv.cfg" -ErrorAction SilentlyContinue | Select-String "^home") -join ""
Anotar ($home_ -like "*ValorSalud\python311*") "El entorno de la aplicacion usa ese Python ($home_)"
$envB = [System.IO.File]::ReadAllBytes("$destino\app\.env")
Anotar (-not ($envB[0] -eq 0xEF -and $envB[1] -eq 0xBB)) "Configuracion .env creada en UTF-8 sin BOM"
$tarea = Get-ScheduledTask -TaskName "ValorSalud" -ErrorAction SilentlyContinue
Anotar ($null -ne $tarea -and $tarea.Principal.UserId -match "SYSTEM") "Tarea de servicio 'ValorSalud' con la cuenta SYSTEM"
Anotar ($null -ne $tarea -and $tarea.Triggers[0].CimClass.CimClassName -match "Boot") "El servicio arranca al encender el equipo"
Anotar ($null -ne (Get-ScheduledTask -TaskName "ValorSalud - Carga diaria" -ErrorAction SilentlyContinue)) "Tarea 'ValorSalud - Carga diaria' (5:30) creada"
$regla = Get-NetFirewallRule -DisplayName "Valor en Salud" -ErrorAction SilentlyContinue
Anotar ($null -ne $regla) "Regla de firewall 'Valor en Salud' (TCP 8501, perfiles $($regla.Profile))"
$standby = (& powercfg /q SCHEME_CURRENT SUB_SLEEP STANDBYIDLE 2>$null | Select-String "AC Power Setting Index") -join ""
Anotar ($standby -match "0x00000000") "Suspension desactivada con corriente ($($standby.Trim()))"
$escritorio = [Environment]::GetFolderPath("CommonDesktopDirectory")
Anotar (Test-Path (Join-Path $escritorio "Valor en Salud - Cargar formulario.lnk")) "Acceso 'Valor en Salud - Cargar formulario' en el escritorio"
Anotar ((Test-Path "$destino\Desinstalar.bat") -and (Test-Path "$destino\Verificar instalacion.bat")) "Archivos de apoyo: $(@(Get-ChildItem $destino -Filter *.bat).Name -join ', ')"

# ------------------------------------------------------------------ 3. El tablero responde, tambien desde la IP
Anotar (Esperar-Http "http://localhost:8501/_stcore/health" 180) "El tablero responde en http://localhost:8501"
$ip = (Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*" } | Select-Object -First 1).IPAddress
Anotar (Esperar-Http "http://${ip}:8501/" 30) "El tablero responde por la IP del equipo (http://${ip}:8501), como lo veria otro PC"
Set-Content -Path (Join-Path $Resultados "ip.txt") -Value $ip

# ------------------------------------------------------------------ 4. Carga del formulario
$antes = Entregas
Start-ScheduledTask -TaskName "ValorSalud - Carga diaria"
$ok = Esperar-Tarea "ValorSalud - Carga diaria" 300
$r = (Get-ScheduledTaskInfo -TaskName "ValorSalud - Carga diaria").LastTaskResult
Anotar ($ok -and $r -eq 0 -and (Entregas) -eq $antes) "Carga diaria con la carpeta vacia: termina bien y no procesa nada (codigo $r)"

Copy-Item (Join-Path $Paquete "prueba\Formulario*.xls*") $fuente
Start-ScheduledTask -TaskName "ValorSalud - Carga diaria"
$ok = Esperar-Tarea "ValorSalud - Carga diaria" 600
$r = (Get-ScheduledTaskInfo -TaskName "ValorSalud - Carga diaria").LastTaskResult
Anotar ($ok -and $r -eq 0 -and (Entregas) -eq ($antes + 1)) "Llega un formulario: la carga diaria lo procesa como SYSTEM (codigo $r, entregas: $(Entregas))"
Start-ScheduledTask -TaskName "ValorSalud - Carga diaria"
$null = Esperar-Tarea "ValorSalud - Carga diaria" 300
Anotar ((Entregas) -eq ($antes + 1)) "El mismo formulario no se procesa dos veces"
Get-ChildItem (Join-Path $datos "logs") -ErrorAction SilentlyContinue | Select-Object -Last 3 | ForEach-Object { Copy-Item $_.FullName $Resultados -ErrorAction SilentlyContinue }

# ------------------------------------------------------------------ 5. Lanzadores
$v = Registrar "3_verificar_instalacion.txt" { "`r`n" | & "$destino\Verificar instalacion.bat" }
Anotar ((($v -join "`n") -match "TODO EN ORDEN") -and -not (($v -join "`n") -match "FALLA")) "'Verificar instalacion.bat' dice TODO EN ORDEN"
$c = Registrar "4_cargar_formulario.txt" { "`r`n" | & "$destino\venv\Scripts\python.exe" "$destino\app\tools\cargar_formulario.py" --sin-preguntas }
Anotar (($c -join "`n") -match "ya se carg") "'Cargar formulario' reconoce que el formulario ya estaba cargado"

# ------------------------------------------------------------------ 6. Reinicio del servicio
Stop-ScheduledTask -TaskName "ValorSalud"
Start-Sleep -Seconds 5
$caido = -not (Esperar-Http "http://localhost:8501/_stcore/health" 5)
Start-ScheduledTask -TaskName "ValorSalud"
Anotar ($caido -and (Esperar-Http "http://localhost:8501/_stcore/health" 180)) "El servicio se detiene y vuelve a arrancar"

exit $script:fallas
